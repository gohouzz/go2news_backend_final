from flask import Flask, jsonify, redirect, url_for, request
import os
import requests
import json
from flask_cors import CORS
from dotenv import load_dotenv
import re
from database import init_app, db
from scheduler import start_article_scheduler, stop_article_scheduler, get_scheduler_status

load_dotenv()
app = Flask(__name__)
CORS(app)

# Initialize secure database connection first
from secure_db import initialize_secure_db, db_manager

# Only initialize if not already connected
if not db_manager.is_connected:
    secure_db_initialized = initialize_secure_db()
else:
    print("✅ Secure database connection already active")
    secure_db_initialized = True

# Initialize database with secure connection
if secure_db_initialized:
    # Update database URL to use secure connection before initializing
    app.config['SQLALCHEMY_DATABASE_URI'] = db_manager.get_database_url()
    print("🔧 Updated database URL to secure connection")
    
    # Initialize database with secure connection
    init_app(app)
else:
    print("❌ Secure database connection not available")
    # Fallback to default initialization
    init_app(app)

# Start the article collection scheduler
scheduler_started = start_article_scheduler()
if scheduler_started:
    print("✅ Article collection scheduler started successfully")
else:
    print("❌ Failed to start article collection scheduler")

@app.route('/health')
def health():
    return jsonify({'status': 'ok'}), 200

@app.route('/')
def home():
    return redirect(url_for('news'))

@app.route('/news')
def news():
    try:
        # Import our database components
        from secure_db import db_manager
        from queries import NewsQueries
        
        # Get parameters from request
        user_params = request.args.to_dict()
        language = user_params.get('language', 'te')
        country = user_params.get('country', 'in')
        size = int(user_params.get('size', 50))
        
        print(f"🔍 Debug: language={language}, country={country}, size={size}")
        
        # Map language codes to full names for database compatibility
        language_mapping = {
            'te': 'telugu',
            'en': 'english', 
            'hi': 'hindi',
            'ta': 'tamil',
            'ml': 'malayalam',
            'bn': 'bengali',
            'gu': 'gujarati',
            'pa': 'punjabi',
            'mr': 'marathi',
            'as': 'assamese',
            'or': 'odia',
            'kn': 'kannada'
        }
        
        # Map country codes to full names for database compatibility
        country_mapping = {
            'in': 'india',
            'us': 'united states',
            'gb': 'united kingdom',
            'ca': 'canada',
            'au': 'australia'
        }
        
        # Convert codes to full names if they exist in mapping
        db_language = language_mapping.get(language, language)
        db_countries = []
        for c in country.split(',') if country else ['in']:
            db_countries.append(country_mapping.get(c, c))
        
        print(f"🔍 Debug: db_language={db_language}, db_countries={db_countries}")
        
        # Use secure database connection
        try:
            # Update the app's database URL to use the secure connection
            from secure_db import db_manager
            if db_manager.is_connected:
                app.config['SQLALCHEMY_DATABASE_URI'] = db_manager.get_database_url()
                print("🔍 Debug: Updated app database URL to secure connection")
            
            print("🔍 Debug: Database connection established")
            # Get news from database using our query system
            articles = NewsQueries.get_articles_with_advanced_filters(
                country=db_countries,
                language=db_language,
                limit=size,
                sort_by='pub_date',
                sort_order='desc'
            )
            print(f"🔍 Debug: Found {len(articles)} articles from database")
            
            # Debug: Check what languages and countries exist in database
            if len(articles) == 0:
                print("🔍 Debug: No articles found, checking available data...")
                # Get a sample of articles to see what's available
                from models import NewsArticle
                sample_articles = NewsArticle.query.limit(5).all()
                for article in sample_articles:
                    print(f"🔍 Debug: Sample article - language: {article.language}, country: {article.country}")
            
            # Convert articles to dictionary format
            news_data = []
            for article in articles:
                article_dict = article.to_dict()
                # Apply content summarization
                if article_dict.get('content'):
                    article_dict['content'] = summarize_text(article_dict['content'])
                news_data.append(article_dict)
            
            # Return response in same format as before
            return jsonify({
                "status": "success",
                "news": news_data,
                "source": "database"
            })
            
        except Exception as db_error:
            print(f"🔍 Debug: Database query error: {db_error}")
            raise
            
    except Exception as e:
        # Fallback to external API if database fails
        print(f"Database error: {e}")
        print(f"🔍 Debug: Exception type: {type(e)}")
        print(f"🔍 Debug: Exception details: {str(e)}")
        return fallback_to_external_api(user_params)

def fallback_to_external_api(user_params):
    """Fallback to external API when database is unavailable"""
    try:
        from newsdataapi import NewsDataApiClient
        
        api_key = 'pub_6ba8c95994ed43399a65b9859a83e0ac'
        api_client = NewsDataApiClient(apikey=api_key)
        
        # Set default parameters
        if 'language' not in user_params:
            user_params['language'] = 'te'
        if 'country' not in user_params:
            user_params['country'] = 'in'
        if 'size' not in user_params:
            user_params['size'] = '50'
        
        # Use NewsDataApiClient with scroll=True
        response = api_client.news_api(
            language=user_params['language'],
            country=user_params['country'],
            size=int(user_params['size']),
            scroll=True,
            max_result=50
        )
        
        # Process articles
        if response and hasattr(response, 'results') and response.results:
            for article in response.results:
                if hasattr(article, 'content') and article.content:
                    article.content = summarize_text(article.content)
        
        # Return response
        return jsonify({
            "status": "success",
            "news": response.results if response and hasattr(response, 'results') else [],
            "source": "external_api"
        })
        
    except Exception as e:
        return jsonify({'error': 'Failed to fetch news', 'details': str(e)}), 500


@app.route('/api/news/search')
def search_news():
    """Advanced news search with database queries"""
    try:
        from secure_db import db_manager
        from queries import NewsQueries
        
        # Get all search parameters
        params = request.args.to_dict()
        
        # Parse parameters for advanced filtering
        search_params = {
            'id': params.get('id'),
            'country': params.get('country', '').split(',') if params.get('country') else None,
            'category': params.get('category', '').split(',') if params.get('category') else None,
            'language': params.get('language'),
            'sentiment': params.get('sentiment'),
            'tag': params.get('tag'),
            'q': params.get('q'),
            'qInTitle': params.get('qInTitle'),
            'qInMeta': params.get('qInMeta'),
            'timeframe': params.get('timeframe'),
            'limit': int(params.get('limit', 50)),
            'sort_by': params.get('sort_by', 'pub_date'),
            'sort_order': params.get('sort_order', 'desc')
        }
        
        # Remove None values
        search_params = {k: v for k, v in search_params.items() if v is not None}
        
        # Use secure database connection
        with db_manager.get_connection() as db:
            articles = NewsQueries.get_articles_with_advanced_filters(**search_params)
            
            # Convert to dictionary format
            news_data = []
            for article in articles:
                article_dict = article.to_dict()
                if article_dict.get('content'):
                    article_dict['content'] = summarize_text(article_dict['content'])
                news_data.append(article_dict)
            
            return jsonify({
                "status": "success",
                "news": news_data,
                "count": len(news_data),
                "filters_applied": search_params,
                "source": "database"
            })
            
    except Exception as e:
        return jsonify({'error': f'Search failed: {str(e)}'}), 500

@app.route('/api/scheduler/status')
def scheduler_status():
    """Get scheduler status"""
    try:
        status = get_scheduler_status()
        return jsonify(status)
    except Exception as e:
        return jsonify({'error': f'Failed to get scheduler status: {str(e)}'}), 500

@app.route('/api/scheduler/start', methods=['POST'])
def start_scheduler():
    """Start the article collection scheduler"""
    try:
        success = start_article_scheduler()
        if success:
            return jsonify({'status': 'success', 'message': 'Scheduler started successfully'})
        else:
            return jsonify({'status': 'error', 'message': 'Failed to start scheduler'}), 500
    except Exception as e:
        return jsonify({'error': f'Failed to start scheduler: {str(e)}'}), 500

@app.route('/api/scheduler/stop', methods=['POST'])
def stop_scheduler():
    """Stop the article collection scheduler"""
    try:
        stop_article_scheduler()
        return jsonify({'status': 'success', 'message': 'Scheduler stopped successfully'})
    except Exception as e:
        return jsonify({'error': f'Failed to stop scheduler: {str(e)}'}), 500

def summarize_text(text, max_words=60):
    """
    Simple text summarization by taking the first 60 words
    and ensuring it ends with a complete sentence.
    """
    if not text:
        return ""
    
    # Remove HTML tags if any
    text = re.sub(r'<[^>]+>', '', text)
    
    # Split into words
    words = text.split()
    
    if len(words) <= max_words:
        return text
    
    # Take first max_words words
    truncated = ' '.join(words[:max_words])
    
    # Try to end with a complete sentence
    sentences = truncated.split('.')
    if len(sentences) > 1:
        # Remove the last incomplete sentence and add period
        complete_text = '.'.join(sentences[:-1]) + '.'
        if len(complete_text.split()) <= max_words:
            return complete_text
    
    # If we can't make a complete sentence, just truncate and add ellipsis
    return truncated + '...'


@app.route('/testjson')
def testjson():
    return jsonify({"hello": "world", "numbers": [1, 2, 3]})

@app.route('/local')
def fetch_firebase_articles():
    """Fetch articles from Firebase 'self_upload_news' collection"""
    try:
        articles = fetch_from_firebase()
        
        if articles is None:
            return jsonify({'error': 'Failed to fetch from Firebase'}), 500
        
        if not articles:
            return jsonify({
                'status': 'success',
                'localnews': [],
                'source': 'firebase'
            })
        
        # Process articles (apply summarization if content exists)
        processed_articles = []
        for article in articles:
            if article.get('content'):
                article['content'] = summarize_text(article['content'])
            processed_articles.append(article)
        
        return jsonify({
            'status': 'success',
            'localnews': processed_articles,
            'source': 'firebase'
        })
        
    except Exception as e:
        return jsonify({'error': f'Failed to fetch Firebase articles: {str(e)}'}), 500


@app.route('/debug/db')
def debug_database():
    """Debug endpoint to check database connection and data"""
    try:
        from models import NewsArticle
        from sqlalchemy import text
        
        # Test basic connection
        result = db.session.execute(text("SELECT 1"))
        print("✅ Basic database connection works")
        
        # Check total articles
        total_articles = NewsArticle.query.count()
        print(f"✅ Total articles in database: {total_articles}")
        
        # Check sample articles
        sample_articles = NewsArticle.query.limit(3).all()
        sample_data = []
        for article in sample_articles:
            sample_data.append({
                'id': article.id,
                'language': article.language,
                'country': article.country,
                'title': article.title[:50] + '...' if article.title else None
            })
        
        return jsonify({
            "status": "success",
            "total_articles": total_articles,
            "sample_articles": sample_data
        })
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "error_type": type(e).__name__
        }), 500

@app.errorhandler(404)
def handle_404(e):
    return jsonify({'error': 'Not Found', 'message': str(e)}), 404

# This function is used to fetch data from firebase
def fetch_from_firebase():
    """
    Fetch articles from Firebase 'self_upload_news' collection
    Returns a list of articles formatted to match /news endpoint response
    """
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore
        import os
        from datetime import datetime
        
        # Initialize Firebase if not already initialized
        if not firebase_admin._apps:
            # Check for Firebase credentials file
            cred_path = 'firebase-credentials.json'
            
            if os.path.exists(cred_path):
                # Use service account credentials file
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred)
                print("✅ Firebase initialized with service account credentials")
            else:
                # Use default credentials (for Google Cloud Platform)
                firebase_admin.initialize_app()
                print("✅ Firebase initialized with default credentials")
        
        # Get Firestore client
        db = firestore.client()
        
        # Reference to the 'self_upload_news' collection
        collection_ref = db.collection('self_upload_news')
        
        # Fetch all documents from the collection
        docs = collection_ref.stream()
        
        formatted_articles = []
        for doc in docs:
            article_data = doc.to_dict()
            
            # Convert Firebase timestamp to proper format
            firebase_timestamp = article_data.get('timestamp')
            if firebase_timestamp:
                # If timestamp is a string, try to parse it
                if isinstance(firebase_timestamp, str):
                    try:
                        # Parse the timestamp string to datetime
                        parsed_timestamp = datetime.fromisoformat(firebase_timestamp.replace('Z', '+00:00'))
                        formatted_timestamp = parsed_timestamp.strftime('%Y-%m-%d %H:%M:%S')
                    except:
                        formatted_timestamp = firebase_timestamp
                else:
                    # If it's already a datetime object
                    formatted_timestamp = firebase_timestamp.strftime('%Y-%m-%d %H:%M:%S')
            else:
                # Use createdAt as fallback, then current time
                created_at = article_data.get('createdAt')
                if created_at:
                    # Convert Firebase timestamp (milliseconds) to datetime
                    if isinstance(created_at, (int, float)):
                        from datetime import datetime, timezone
                        created_dt = datetime.fromtimestamp(created_at / 1000, tz=timezone.utc)
                        formatted_timestamp = created_dt.strftime('%Y-%m-%d %H:%M:%S')
                    else:
                        formatted_timestamp = str(created_at)
                else:
                    formatted_timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Format article to match /news endpoint structure
            formatted_article = {
                # Core fields (matching /news response)
                'id': article_data.get('firebase_id', doc.id),  # Use Firebase ID as article ID
                'title': article_data.get('title', ''),
                'description': article_data.get('description', ''),
                'content': article_data.get('content', ''),
                'url': article_data.get('url', ''),
                'image_url': article_data.get('image_url', ''),
                'language': article_data.get('language', 'telugu'),
                'country': article_data.get('country', 'india'),
                'category': article_data.get('category', 'general'),
                'pub_date': formatted_timestamp,
                'source_id': article_data.get('source_id', 'self_upload'),
                'source_name': article_data.get('source_name', 'Self Upload'),
                'author': article_data.get('author', ''),
                'sentiment': article_data.get('sentiment', 'neutral'),
                'tags': article_data.get('tags', []),
                
                # Additional fields from /news response (set to null if not available)
                'ai_content': None,
                'ai_org': None,
                'ai_region': None,
                'ai_summary': None,
                'ai_tag': article_data.get('tags', []),
                'article_id': article_data.get('firebase_id', doc.id),
                'creator': [article_data.get('author', '')] if article_data.get('author') else [],
                'duplicate': False,
                'keywords': article_data.get('tags', []),
                'link': article_data.get('url', ''),
                'pubDate': formatted_timestamp,
                'pubDateTZ': 'UTC',
                'sentiment_stats': {
                    'negative': 0.0,
                    'neutral': 99.0,
                    'positive': 0.0
                },
                'source_icon': None,
                'source_priority': 999999,  # Low priority for self-uploaded content
                'source_url': None,
                'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'video_url': article_data.get('video_url', None),
                'longitude_lat': article_data.get('longitude_lat', None),
                'pincode': article_data.get('pincode', None),
                'location_name': article_data.get('location_name', None),                # Firebase-specific fields (preserved)
                'firebase_id': doc.id,
                'authorId': article_data.get('authorId', ''),
                'createdAt': article_data.get('createdAt', ''),
                'comments': article_data.get('comments', []),
                'dislikes': article_data.get('dislikes', 0),
                'likes': article_data.get('likes', 0),
                'isUserUpload': article_data.get('isUserUpload', True),
                'status': article_data.get('status', 'pending'),
                'media_type': article_data.get('media_type', ''),
            }
            
            # Ensure required fields exist
            if formatted_article['title']:
                formatted_articles.append(formatted_article)
        
        print(f"✅ Fetched {len(formatted_articles)} articles from Firebase 'self_upload_news' collection")
        return formatted_articles
        
    except ImportError:
        print("❌ Firebase Admin SDK not installed. Install with: pip install firebase-admin")
        return None
    except Exception as e:
        print(f"❌ Error fetching from Firebase: {str(e)}")
        return None
if __name__ == '__main__': 
    # print(fetch_from_firebase())
    try:
        # print(fetch_from_firebase())
        app.run(host='0.0.0.0', port=5001, debug=False)
        
    except KeyboardInterrupt:
        print("\n🛑 Shutting down application...")
        from secure_db import cleanup_secure_db
        cleanup_secure_db()
        print("✅ Application shutdown complete")
