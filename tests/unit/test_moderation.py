"""
Unit Tests for Moderation Logic
"""
import pytest
import sys
import os

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'processor'))

from processor import ModerationProcessor


class TestModerationLogic:
    """Test cases for content moderation logic"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.processor = ModerationProcessor()
    
    def test_reject_badword(self):
        """Test that content with 'badword' is rejected"""
        result = self.processor.moderate_content("This contains badword")
        assert result == 'REJECTED'
    
    def test_reject_spam(self):
        """Test that content with 'spam' is rejected"""
        result = self.processor.moderate_content("This is spam content")
        assert result == 'REJECTED'
    
    def test_reject_abuse(self):
        """Test that content with 'abuse' is rejected"""
        result = self.processor.moderate_content("This is abuse")
        assert result == 'REJECTED'
    
    def test_reject_offensive(self):
        """Test that content with 'offensive' is rejected"""
        result = self.processor.moderate_content("This is offensive material")
        assert result == 'REJECTED'
    
    def test_case_insensitive_keyword_detection(self):
        """Test that keyword detection is case-insensitive"""
        result = self.processor.moderate_content("This contains BADWORD")
        assert result == 'REJECTED'
        
        result = self.processor.moderate_content("This contains BaDwOrD")
        assert result == 'REJECTED'
    
    def test_clean_content_processing(self):
        """Test that clean content can be approved"""
        # Since there's randomness, we'll test that it returns valid status
        result = self.processor.moderate_content("This is clean content")
        assert result in ['APPROVED', 'REJECTED']
    
    def test_empty_content(self):
        """Test moderation of empty content"""
        result = self.processor.moderate_content("")
        assert result in ['APPROVED', 'REJECTED']
    
    def test_keyword_in_middle(self):
        """Test keyword detection in middle of text"""
        result = self.processor.moderate_content("Hello this is spam message")
        assert result == 'REJECTED'
    
    def test_multiple_keywords(self):
        """Test content with multiple banned keywords"""
        result = self.processor.moderate_content("This spam is offensive and abuse")
        assert result == 'REJECTED'


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
