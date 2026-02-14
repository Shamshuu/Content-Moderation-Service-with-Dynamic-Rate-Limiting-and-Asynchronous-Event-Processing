"""
Integration Tests for Content Moderation Service
Tests the complete flow from API submission to moderation processing
"""
import pytest
import requests
import time
import psycopg2
import os


# Test configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://user:password@localhost:5432/moderation_db"
)


class TestContentModerationFlow:
    """Integration tests for complete moderation flow"""
    
    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        """Setup and teardown for each test"""
        # Wait for services to be ready
        self._wait_for_api()
        yield
        # Cleanup after test
        self._cleanup_test_data()
    
    def _wait_for_api(self, timeout=30):
        """Wait for API to be ready"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                response = requests.get(f"{API_BASE_URL}/health", timeout=2)
                if response.status_code == 200:
                    return
            except requests.exceptions.RequestException:
                pass
            time.sleep(1)
        
        pytest.fail("API did not become ready in time")
    
    def _cleanup_test_data(self):
        """Clean up test data from database"""
        try:
            conn = psycopg2.connect(DATABASE_URL)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM content WHERE user_id LIKE 'test_%'")
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"Cleanup error: {e}")
    
    def test_submit_content_success(self):
        """Test successful content submission"""
        payload = {
            "text": "This is a test message",
            "userId": "test_user_1"
        }
        
        response = requests.post(
            f"{API_BASE_URL}/api/v1/content/submit",
            json=payload
        )
        
        assert response.status_code == 202
        data = response.json()
        assert "contentId" in data
        assert len(data["contentId"]) == 36  # UUID length
    
    def test_submit_and_check_pending_status(self):
        """Test that submitted content initially has PENDING status"""
        payload = {
            "text": "Another test message",
            "userId": "test_user_2"
        }
        
        # Submit content
        response = requests.post(
            f"{API_BASE_URL}/api/v1/content/submit",
            json=payload
        )
        
        assert response.status_code == 202
        content_id = response.json()["contentId"]
        
        # Check status immediately
        status_response = requests.get(
            f"{API_BASE_URL}/api/v1/content/{content_id}/status"
        )
        
        assert status_response.status_code == 200
        status_data = status_response.json()
        assert status_data["contentId"] == content_id
        assert status_data["status"] == "PENDING"
    
    def test_moderation_processing(self):
        """Test that content gets moderated asynchronously"""
        payload = {
            "text": "Clean content for moderation",
            "userId": "test_user_3"
        }
        
        # Submit content
        response = requests.post(
            f"{API_BASE_URL}/api/v1/content/submit",
            json=payload
        )
        
        content_id = response.json()["contentId"]
        
        # Wait for moderation (max 10 seconds)
        max_wait = 10
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            status_response = requests.get(
                f"{API_BASE_URL}/api/v1/content/{content_id}/status"
            )
            
            status_data = status_response.json()
            
            if status_data["status"] in ["APPROVED", "REJECTED"]:
                # Moderation completed
                assert status_data["status"] in ["APPROVED", "REJECTED"]
                assert "moderatedAt" in status_data
                return
            
            time.sleep(0.5)
        
        pytest.fail("Content was not moderated within timeout period")
    
    def test_rejected_content(self):
        """Test that content with banned keywords gets rejected"""
        payload = {
            "text": "This message contains badword",
            "userId": "test_user_4"
        }
        
        # Submit content
        response = requests.post(
            f"{API_BASE_URL}/api/v1/content/submit",
            json=payload
        )
        
        content_id = response.json()["contentId"]
        
        # Wait for moderation
        time.sleep(3)
        
        status_response = requests.get(
            f"{API_BASE_URL}/api/v1/content/{content_id}/status"
        )
        
        status_data = status_response.json()
        assert status_data["status"] == "REJECTED"
    
    def test_rate_limiting(self):
        """Test that rate limiting is enforced"""
        user_id = "test_user_rate_limit"
        
        # Send requests until rate limited
        responses = []
        for i in range(10):
            payload = {
                "text": f"Rate limit test message {i}",
                "userId": user_id
            }
            
            response = requests.post(
                f"{API_BASE_URL}/api/v1/content/submit",
                json=payload
            )
            
            responses.append(response.status_code)
            
            # Short delay between requests
            time.sleep(0.1)
        
        # Should have at least one 429 (rate limited) response
        assert 429 in responses
        
        # Should also have some 202 (accepted) responses
        assert 202 in responses
    
    def test_invalid_content_id(self):
        """Test querying status with invalid content ID"""
        response = requests.get(
            f"{API_BASE_URL}/api/v1/content/invalid-id/status"
        )
        
        assert response.status_code == 404
        data = response.json()
        assert "error" in data
    
    def test_missing_text_field(self):
        """Test submission with missing text field"""
        payload = {
            "userId": "test_user_5"
        }
        
        response = requests.post(
            f"{API_BASE_URL}/api/v1/content/submit",
            json=payload
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_empty_text_field(self):
        """Test submission with empty text field"""
        payload = {
            "text": "",
            "userId": "test_user_6"
        }
        
        response = requests.post(
            f"{API_BASE_URL}/api/v1/content/submit",
            json=payload
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_missing_user_id_field(self):
        """Test submission with missing userId field"""
        payload = {
            "text": "Some content"
        }
        
        response = requests.post(
            f"{API_BASE_URL}/api/v1/content/submit",
            json=payload
        )
        
        assert response.status_code == 422  # Validation error


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
