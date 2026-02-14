#!/bin/bash

# Test Script for Content Moderation Service
# This script demonstrates the API functionality

API_URL="http://localhost:8000"

echo "========================================="
echo "Content Moderation Service - Test Script"
echo "========================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if API is running
echo -e "${YELLOW}1. Checking API health...${NC}"
HEALTH=$(curl -s -w "\n%{http_code}" $API_URL/health)
HTTP_CODE=$(echo "$HEALTH" | tail -n 1)
RESPONSE=$(echo "$HEALTH" | head -n -1)

if [ "$HTTP_CODE" -eq 200 ]; then
    echo -e "${GREEN}✓ API is healthy${NC}"
    echo "Response: $RESPONSE"
else
    echo -e "${RED}✗ API is not responding${NC}"
    echo "Please start services with: docker-compose up"
    exit 1
fi

echo ""
echo -e "${YELLOW}2. Submitting valid content...${NC}"
SUBMIT_RESPONSE=$(curl -s -w "\n%{http_code}" -X POST $API_URL/api/v1/content/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "This is a test message", "userId": "test_user_1"}')

HTTP_CODE=$(echo "$SUBMIT_RESPONSE" | tail -n 1)
RESPONSE=$(echo "$SUBMIT_RESPONSE" | head -n -1)

if [ "$HTTP_CODE" -eq 202 ]; then
    echo -e "${GREEN}✓ Content submitted successfully${NC}"
    CONTENT_ID=$(echo "$RESPONSE" | grep -o '"contentId":"[^"]*"' | cut -d'"' -f4)
    echo "Content ID: $CONTENT_ID"
else
    echo -e "${RED}✗ Failed to submit content (HTTP $HTTP_CODE)${NC}"
    echo "Response: $RESPONSE"
fi

echo ""
echo -e "${YELLOW}3. Checking content status (should be PENDING)...${NC}"
sleep 1
STATUS_RESPONSE=$(curl -s -w "\n%{http_code}" $API_URL/api/v1/content/$CONTENT_ID/status)
HTTP_CODE=$(echo "$STATUS_RESPONSE" | tail -n 1)
RESPONSE=$(echo "$STATUS_RESPONSE" | head -n -1)

if [ "$HTTP_CODE" -eq 200 ]; then
    echo -e "${GREEN}✓ Status retrieved${NC}"
    echo "Response: $RESPONSE"
else
    echo -e "${RED}✗ Failed to get status (HTTP $HTTP_CODE)${NC}"
fi

echo ""
echo -e "${YELLOW}4. Waiting for moderation to complete...${NC}"
sleep 3

STATUS_RESPONSE=$(curl -s -w "\n%{http_code}" $API_URL/api/v1/content/$CONTENT_ID/status)
RESPONSE=$(echo "$STATUS_RESPONSE" | head -n -1)
STATUS=$(echo "$RESPONSE" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)

echo -e "${GREEN}✓ Final status: $STATUS${NC}"
echo "Response: $RESPONSE"

echo ""
echo -e "${YELLOW}5. Testing rate limiting (sending 10 requests)...${NC}"
RATE_LIMITED=0
ACCEPTED=0

for i in {1..10}; do
    RESPONSE=$(curl -s -w "\n%{http_code}" -X POST $API_URL/api/v1/content/submit \
      -H "Content-Type: application/json" \
      -d "{\"text\": \"Rate limit test $i\", \"userId\": \"rate_test_user\"}")
    
    HTTP_CODE=$(echo "$RESPONSE" | tail -n 1)
    
    if [ "$HTTP_CODE" -eq 429 ]; then
        RATE_LIMITED=$((RATE_LIMITED + 1))
    elif [ "$HTTP_CODE" -eq 202 ]; then
        ACCEPTED=$((ACCEPTED + 1))
    fi
    
    sleep 0.1
done

echo -e "${GREEN}✓ Accepted: $ACCEPTED, Rate Limited: $RATE_LIMITED${NC}"

if [ "$RATE_LIMITED" -gt 0 ]; then
    echo -e "${GREEN}✓ Rate limiting is working correctly${NC}"
else
    echo -e "${YELLOW}⚠ Rate limiting might not be triggered (try faster requests)${NC}"
fi

echo ""
echo -e "${YELLOW}6. Testing content with banned keyword...${NC}"
BANNED_RESPONSE=$(curl -s -w "\n%{http_code}" -X POST $API_URL/api/v1/content/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "This message contains badword", "userId": "test_user_2"}')

HTTP_CODE=$(echo "$BANNED_RESPONSE" | tail -n 1)
RESPONSE=$(echo "$BANNED_RESPONSE" | head -n -1)

if [ "$HTTP_CODE" -eq 202 ]; then
    BANNED_CONTENT_ID=$(echo "$RESPONSE" | grep -o '"contentId":"[^"]*"' | cut -d'"' -f4)
    echo -e "${GREEN}✓ Content submitted${NC}"
    echo "Content ID: $BANNED_CONTENT_ID"
    
    echo "Waiting for moderation..."
    sleep 3
    
    BANNED_STATUS=$(curl -s $API_URL/api/v1/content/$BANNED_CONTENT_ID/status)
    STATUS=$(echo "$BANNED_STATUS" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)
    
    if [ "$STATUS" == "REJECTED" ]; then
        echo -e "${GREEN}✓ Content correctly rejected due to banned keyword${NC}"
    else
        echo -e "${YELLOW}⚠ Content status: $STATUS (expected REJECTED)${NC}"
    fi
    echo "Response: $BANNED_STATUS"
fi

echo ""
echo -e "${YELLOW}7. Testing invalid requests...${NC}"

# Empty text
INVALID_RESPONSE=$(curl -s -w "\n%{http_code}" -X POST $API_URL/api/v1/content/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "", "userId": "test_user"}')
HTTP_CODE=$(echo "$INVALID_RESPONSE" | tail -n 1)

if [ "$HTTP_CODE" -eq 422 ]; then
    echo -e "${GREEN}✓ Empty text correctly rejected (HTTP 422)${NC}"
else
    echo -e "${YELLOW}⚠ Unexpected response for empty text (HTTP $HTTP_CODE)${NC}"
fi

# Missing userId
INVALID_RESPONSE=$(curl -s -w "\n%{http_code}" -X POST $API_URL/api/v1/content/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "Some text"}')
HTTP_CODE=$(echo "$INVALID_RESPONSE" | tail -n 1)

if [ "$HTTP_CODE" -eq 422 ]; then
    echo -e "${GREEN}✓ Missing userId correctly rejected (HTTP 422)${NC}"
else
    echo -e "${YELLOW}⚠ Unexpected response for missing userId (HTTP $HTTP_CODE)${NC}"
fi

# Invalid content ID
INVALID_RESPONSE=$(curl -s -w "\n%{http_code}" $API_URL/api/v1/content/invalid-id/status)
HTTP_CODE=$(echo "$INVALID_RESPONSE" | tail -n 1)

if [ "$HTTP_CODE" -eq 404 ]; then
    echo -e "${GREEN}✓ Invalid content ID correctly returns 404${NC}"
else
    echo -e "${YELLOW}⚠ Unexpected response for invalid ID (HTTP $HTTP_CODE)${NC}"
fi

echo ""
echo "========================================="
echo -e "${GREEN}Testing complete!${NC}"
echo "========================================="
