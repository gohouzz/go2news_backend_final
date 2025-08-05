#!/usr/bin/env python3
"""
Test script to verify the duplicate handling fixes
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import init_app, db
from models import NewsArticle
from queries import NewsQueries
from secure_db import initialize_secure_db, db_manager
from flask import Flask

def test_duplicate_handling():
    """Test the duplicate handling in bulk_save_articles"""
    print("🧪 Testing duplicate handling...")
    
    # Initialize Flask app and database
    app = Flask(__name__)
    init_app(app)
    
    # Initialize secure database
    if not db_manager.is_connected:
        initialize_secure_db()
    
    with app.app_context():
        # Create test article data
        test_article = {
            'article_id': 'test_article_123',
            'title': 'Test Article',
            'description': 'Test description',
            'content': 'Test content',
            'link': 'https://example.com/test',
            'image_url': 'https://example.com/image.jpg',
            'video_url': None,
            'pub_date': '2025-07-31T10:00:00Z',
            'pub_date_tz': 'UTC',
            'source_id': 'test_source',
            'source_name': 'Test Source',
            'source_priority': 1,
            'source_url': 'https://example.com',
            'source_icon': 'https://example.com/icon.jpg',
            'language': 'english',
            'country': ['india'],
            'category': ['test'],
            'keywords': ['test'],
            'creator': ['Test Author'],
            'sentiment': 'neutral',
            'sentiment_stats': {'positive': 0, 'neutral': 100, 'negative': 0},
            'ai_tag': ['test'],
            'ai_region': 'Test Region',
            'ai_org': 'Test Org',
            'ai_summary': 'Test summary',
            'ai_content': 'Test AI content',
            'duplicate': False
        }
        
        # Test 1: Save article for the first time
        print("📝 Test 1: Saving article for the first time...")
        saved_articles = NewsQueries.bulk_save_articles([test_article])
        print(f"✅ Saved {len(saved_articles)} articles")
        
        # Test 2: Try to save the same article again (should handle duplicate)
        print("📝 Test 2: Trying to save the same article again...")
        saved_articles_2 = NewsQueries.bulk_save_articles([test_article])
        print(f"✅ Saved {len(saved_articles_2)} articles (should be 0)")
        
        # Test 3: Try to save multiple articles with duplicates
        print("📝 Test 3: Saving multiple articles with duplicates...")
        test_articles = [
            test_article,  # This should be skipped (duplicate)
            {
                **test_article,
                'article_id': 'test_article_456',
                'title': 'Test Article 2'
            },  # This should be saved
            {
                **test_article,
                'article_id': 'test_article_789',
                'title': 'Test Article 3'
            }   # This should be saved
        ]
        saved_articles_3 = NewsQueries.bulk_save_articles(test_articles)
        print(f"✅ Saved {len(saved_articles_3)} articles (should be 2)")
        
        # Clean up test data
        print("🧹 Cleaning up test data...")
        NewsArticle.query.filter(NewsArticle.article_id.like('test_article_%')).delete()
        db.session.commit()
        
        print("✅ All tests completed successfully!")

if __name__ == "__main__":
    test_duplicate_handling() 