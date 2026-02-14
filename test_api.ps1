# Content Moderation Service - Test Script for Windows
# Run with: .\test_api.ps1

$API_URL = "http://localhost:8000"

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Content Moderation Service - Test Script" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""

# Function to make API calls
function Invoke-APICall {
    param (
        [string]$Method,
        [string]$Endpoint,
        [string]$Body
    )
    
    try {
        if ($Body) {
            $response = Invoke-WebRequest -Uri "$API_URL$Endpoint" -Method $Method -Body $Body -ContentType "application/json" -UseBasicParsing
        } else {
            $response = Invoke-WebRequest -Uri "$API_URL$Endpoint" -Method $Method -UseBasicParsing
        }
        return @{
            StatusCode = $response.StatusCode
            Content = $response.Content
        }
    } catch {
        return @{
            StatusCode = $_.Exception.Response.StatusCode.value__
            Content = $_.Exception.Response
        }
    }
}

# 1. Check API health
Write-Host "1. Checking API health..." -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod -Uri "$API_URL/health" -Method Get
    Write-Host "✓ API is healthy" -ForegroundColor Green
    Write-Host "Response: $($health | ConvertTo-Json)" -ForegroundColor Gray
} catch {
    Write-Host "✗ API is not responding" -ForegroundColor Red
    Write-Host "Please start services with: docker-compose up" -ForegroundColor Red
    exit 1
}

Write-Host ""

# 2. Submit valid content
Write-Host "2. Submitting valid content..." -ForegroundColor Yellow
$submitBody = @{
    text = "This is a test message"
    userId = "test_user_1"
} | ConvertTo-Json

try {
    $submit = Invoke-RestMethod -Uri "$API_URL/api/v1/content/submit" -Method Post -Body $submitBody -ContentType "application/json"
    Write-Host "✓ Content submitted successfully" -ForegroundColor Green
    $contentId = $submit.contentId
    Write-Host "Content ID: $contentId" -ForegroundColor Gray
} catch {
    Write-Host "✗ Failed to submit content" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
}

Write-Host ""

# 3. Check initial status
Write-Host "3. Checking content status (should be PENDING)..." -ForegroundColor Yellow
Start-Sleep -Seconds 1

try {
    $status = Invoke-RestMethod -Uri "$API_URL/api/v1/content/$contentId/status" -Method Get
    Write-Host "✓ Status retrieved" -ForegroundColor Green
    Write-Host "Response: $($status | ConvertTo-Json)" -ForegroundColor Gray
} catch {
    Write-Host "✗ Failed to get status" -ForegroundColor Red
}

Write-Host ""

# 4. Wait for moderation
Write-Host "4. Waiting for moderation to complete..." -ForegroundColor Yellow
Start-Sleep -Seconds 3

try {
    $finalStatus = Invoke-RestMethod -Uri "$API_URL/api/v1/content/$contentId/status" -Method Get
    Write-Host "✓ Final status: $($finalStatus.status)" -ForegroundColor Green
    Write-Host "Response: $($finalStatus | ConvertTo-Json)" -ForegroundColor Gray
} catch {
    Write-Host "✗ Failed to get final status" -ForegroundColor Red
}

Write-Host ""

# 5. Test rate limiting
Write-Host "5. Testing rate limiting (sending 10 requests)..." -ForegroundColor Yellow
$rateLimited = 0
$accepted = 0

for ($i = 1; $i -le 10; $i++) {
    $rateLimitBody = @{
        text = "Rate limit test $i"
        userId = "rate_test_user"
    } | ConvertTo-Json
    
    try {
        Invoke-RestMethod -Uri "$API_URL/api/v1/content/submit" -Method Post -Body $rateLimitBody -ContentType "application/json" | Out-Null
        $accepted++
    } catch {
        if ($_.Exception.Response.StatusCode.value__ -eq 429) {
            $rateLimited++
        }
    }
    
    Start-Sleep -Milliseconds 100
}

Write-Host "✓ Accepted: $accepted, Rate Limited: $rateLimited" -ForegroundColor Green

if ($rateLimited -gt 0) {
    Write-Host "✓ Rate limiting is working correctly" -ForegroundColor Green
} else {
    Write-Host "⚠ Rate limiting might not be triggered" -ForegroundColor Yellow
}

Write-Host ""

# 6. Test banned keyword
Write-Host "6. Testing content with banned keyword..." -ForegroundColor Yellow
$bannedBody = @{
    text = "This message contains badword"
    userId = "test_user_2"
} | ConvertTo-Json

try {
    $bannedSubmit = Invoke-RestMethod -Uri "$API_URL/api/v1/content/submit" -Method Post -Body $bannedBody -ContentType "application/json"
    $bannedContentId = $bannedSubmit.contentId
    Write-Host "✓ Content submitted" -ForegroundColor Green
    Write-Host "Content ID: $bannedContentId" -ForegroundColor Gray
    
    Write-Host "Waiting for moderation..." -ForegroundColor Gray
    Start-Sleep -Seconds 3
    
    $bannedStatus = Invoke-RestMethod -Uri "$API_URL/api/v1/content/$bannedContentId/status" -Method Get
    
    if ($bannedStatus.status -eq "REJECTED") {
        Write-Host "✓ Content correctly rejected due to banned keyword" -ForegroundColor Green
    } else {
        Write-Host "⚠ Content status: $($bannedStatus.status) (expected REJECTED)" -ForegroundColor Yellow
    }
    Write-Host "Response: $($bannedStatus | ConvertTo-Json)" -ForegroundColor Gray
} catch {
    Write-Host "✗ Failed during banned keyword test" -ForegroundColor Red
}

Write-Host ""

# 7. Test invalid requests
Write-Host "7. Testing invalid requests..." -ForegroundColor Yellow

# Empty text
try {
    $emptyBody = @{
        text = ""
        userId = "test_user"
    } | ConvertTo-Json
    
    Invoke-RestMethod -Uri "$API_URL/api/v1/content/submit" -Method Post -Body $emptyBody -ContentType "application/json" | Out-Null
    Write-Host "⚠ Empty text was accepted (should be rejected)" -ForegroundColor Yellow
} catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 422) {
        Write-Host "✓ Empty text correctly rejected (HTTP 422)" -ForegroundColor Green
    }
}

# Missing userId
try {
    $missingBody = @{
        text = "Some text"
    } | ConvertTo-Json
    
    Invoke-RestMethod -Uri "$API_URL/api/v1/content/submit" -Method Post -Body $missingBody -ContentType "application/json" | Out-Null
    Write-Host "⚠ Missing userId was accepted (should be rejected)" -ForegroundColor Yellow
} catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 422) {
        Write-Host "✓ Missing userId correctly rejected (HTTP 422)" -ForegroundColor Green
    }
}

# Invalid content ID
try {
    Invoke-RestMethod -Uri "$API_URL/api/v1/content/invalid-id/status" -Method Get | Out-Null
    Write-Host "⚠ Invalid ID was accepted (should return 404)" -ForegroundColor Yellow
} catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 404) {
        Write-Host "✓ Invalid content ID correctly returns 404" -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Testing complete!" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Cyan
