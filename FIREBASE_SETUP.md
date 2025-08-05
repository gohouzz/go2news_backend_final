# Firebase Setup Guide for Go2News Backend

## Overview
This guide helps you set up Firebase integration to fetch articles from the 'self_upload_news' collection.

## Prerequisites
1. Firebase project created
2. Firestore database enabled
3. Service account credentials

## Step 1: Install Firebase Dependencies

```bash
pip install firebase-admin
```

## Step 2: Firebase Project Setup

### 2.1 Create Firebase Project
1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Create a new project or select existing project
3. Enable Firestore Database
4. Create collection named `self_upload_news`

### 2.2 Get Service Account Credentials
1. Go to Project Settings > Service Accounts
2. Click "Generate new private key"
3. Download the JSON file
4. Save as `firebase-credentials.json` in your project root

## Step 3: Environment Configuration

Add to your `.env` file:
```env
# Firebase Configuration
FIREBASE_CREDENTIALS_PATH=firebase-credentials.json
FIREBASE_PROJECT_ID=your-project-id
```

## Step 4: Firebase Collection Structure

Your `self_upload_news` collection should have documents with this structure:

```json
{
  "title": "Article Title",
  "description": "Article description",
  "content": "Full article content",
  "url": "https://example.com/article",
  "image_url": "https://example.com/image.jpg",
  "language": "telugu",
  "country": "india",
  "category": "general",
  "timestamp": "2024-01-01T00:00:00Z",
  "source_id": "self_upload",
  "source_name": "Self Upload",
  "author": "Author Name",
  "sentiment": "positive",
  "tags": ["tag1", "tag2"]
}
```

## Step 5: API Endpoints

### Fetch Firebase Articles
```bash
GET /api/firebase/fetch
```

Response:
```json
{
  "status": "success",
  "articles": [...],
  "count": 5,
  "source": "firebase"
}
```

### Save Firebase Articles to Database
```bash
POST /api/firebase/save-to-db
```

Response:
```json
{
  "status": "success",
  "message": "Saved 5 Firebase articles to database",
  "saved_count": 5,
  "total_firebase_articles": 5
}
```

## Step 6: Integration with Main News Endpoint

The Firebase articles can be integrated into your main `/news` endpoint by:

1. Fetching from database first
2. If no results, fetch from Firebase
3. Combine results if needed

## Step 7: Security Rules

Set up Firestore security rules:

```javascript
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /self_upload_news/{document} {
      allow read: if true;  // Allow reading for your app
      allow write: if request.auth != null;  // Require auth for writing
    }
  }
}
```

## Step 8: Testing

### Test Firebase Connection
```bash
curl http://localhost:5001/api/firebase/fetch
```

### Test Database Integration
```bash
curl -X POST http://localhost:5001/api/firebase/save-to-db
```

## Troubleshooting

### Common Issues:

1. **Firebase credentials not found**
   - Ensure `firebase-credentials.json` exists in project root
   - Check file permissions

2. **Collection not found**
   - Verify collection name is exactly `self_upload_news`
   - Check Firestore rules

3. **Authentication errors**
   - Verify service account has proper permissions
   - Check project ID matches

4. **Import errors**
   - Install firebase-admin: `pip install firebase-admin`
   - Check Python environment

## Advanced Configuration

### Custom Collection Name
To use a different collection name, modify the function:

```python
collection_ref = db.collection('your_collection_name')
```

### Filtering Articles
Add filters to the Firebase query:

```python
# Filter by language
docs = collection_ref.where('language', '==', 'telugu').stream()

# Filter by date
from datetime import datetime
docs = collection_ref.where('timestamp', '>=', datetime(2024, 1, 1)).stream()
```

### Pagination
Implement pagination for large collections:

```python
# Get first 10 documents
docs = collection_ref.limit(10).stream()

# Get next page using cursor
last_doc = None
for doc in docs:
    last_doc = doc
```

## Monitoring and Logs

Check Firebase operations in your application logs:
- Successful fetches: `✅ Fetched X articles from Firebase`
- Errors: `❌ Error fetching from Firebase: [error details]`

## Best Practices

1. **Error Handling**: Always wrap Firebase operations in try-catch
2. **Connection Management**: Firebase handles connections automatically
3. **Data Validation**: Validate article data before saving to database
4. **Rate Limiting**: Be mindful of Firestore read/write limits
5. **Backup**: Regularly backup your Firebase data 