import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.db.base import Base, get_db
from app.services.name_matcher import NameMatcher
from app.models import NameEntry, NameVariant, User, UserRole
from app.core.security import get_password_hash

# Test client
client = TestClient(app)

# Test data
TEST_NAMES = [
    {
        'canonical_name_en': 'Krishna',
        'canonical_native': 'कृष्ण',
        'language': 'hi',
        'variants': [
            {'variant_text': 'Krisna', 'variant_language': 'en', 'variant_type': 'transliteration'},
            {'variant_text': 'Krsna', 'variant_language': 'sa', 'variant_type': 'alternate'},
        ]
    },
    {
        'canonical_name_en': 'Priya',
        'canonical_native': 'प्रिया',
        'language': 'hi',
        'variants': [
            {'variant_text': 'Priyanka', 'variant_language': 'hi', 'variant_type': 'diminutive'},
        ]
    },
    {
        'canonical_name_en': 'Alex',
        'canonical_native': 'Alex',
        'language': 'en',
        'variants': [
            {'variant_text': 'Alexander', 'variant_language': 'en', 'variant_type': 'formal'},
            {'variant_text': 'Sasha', 'variant_language': 'ru', 'variant_type': 'diminutive'},
        ]
    },
]

# Fixtures
@pytest.fixture(scope="module")
def db_session():
    # Set up test database
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    
    SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    # Create tables
    Base.metadata.create_all(bind=engine)
    
    # Create a test session
    db = TestingSessionLocal()
    
    # Insert test data
    for name_data in TEST_NAMES:
        variants = name_data.pop('variants', [])
        name_entry = NameEntry(**name_data)
        db.add(name_entry)
        db.flush()
        
        for variant_data in variants:
            variant = NameVariant(
                name_entry_id=name_entry.id,
                **variant_data
            )
            db.add(variant)
    
    # Create a test user
    test_user = User(
        email="test@example.com",
        hashed_password=get_password_hash("testpass123"),
        full_name="Test User",
        role=UserRole.USER,
        is_active=True
    )
    db.add(test_user)
    db.commit()
    
    yield db
    
    # Clean up
    db.close()
    Base.metadata.drop_all(bind=engine)

# Tests
def test_name_matcher_initialization(db_session):
    """Test that the name matcher initializes correctly."""
    matcher = NameMatcher(db_session)
    assert matcher is not None
    assert hasattr(matcher, '_name_cache')

@pytest.mark.asyncio
async def test_load_names(db_session):
    """Test loading names into the cache."""
    matcher = NameMatcher(db_session)
    await matcher.load_names()
    
    # Check that names are loaded
    assert len(matcher._name_cache) > 0
    assert 'hi' in matcher._name_cache
    assert 'en' in matcher._name_cache
    
    # Check that variants are loaded
    for lang, entries in matcher._name_cache.items():
        for entry_id, entry_data in entries.items():
            assert 'canonical_name_en' in entry_data
            assert 'canonical_native' in entry_data
            assert 'variants' in entry_data

@pytest.mark.asyncio
async def test_correct_name_exact_match(db_session):
    """Test name correction with an exact match."""
    matcher = NameMatcher(db_session)
    await matcher.load_names('hi')
    
    # Test exact match
    result = await matcher.correct_name("Krishna", "hi")
    assert result.corrected_name == "Krishna"
    assert result.confidence == 1.0

@pytest.mark.asyncio
async def test_correct_name_variant_match(db_session):
    """Test name correction with a variant match."""
    matcher = NameMatcher(db_session)
    await matcher.load_names('hi')
    
    # Test variant match
    result = await matcher.correct_name("Krisna", "hi")
    assert result.corrected_name == "Krishna"
    assert result.confidence > 0.8  # Should be high confidence

@pytest.mark.asyncio
async def test_correct_name_no_match(db_session):
    """Test name correction with no good match."""
    matcher = NameMatcher(db_session)
    await matcher.load_names('en')
    
    # Test with no good match
    result = await matcher.correct_name("Nonexistentname", "en", min_confidence=0.9)
    assert result.corrected_name == "Nonexistentname"  # Returns input
    assert result.confidence == 0.0

@pytest.mark.asyncio
async def test_search_names(db_session):
    """Test searching for names."""
    matcher = NameMatcher(db_session)
    await matcher.load_names()
    
    # Search for a name
    results = await matcher.search_names("Kris", min_confidence=0.5)
    assert len(results) > 0
    assert any(r['canonical_name_en'] == 'Krishna' for r in results)
    
    # Search with language filter
    results = await matcher.search_names("Alex", language='hi', min_confidence=0.5)
    assert len(results) == 0  # Shouldn't find Alex in Hindi names
    
    # Search with low confidence threshold
    results = await matcher.search_names("xyz", min_confidence=0.1)
    assert len(results) > 0  # Should find some matches with very low confidence

# Test the API endpoints
def test_name_correction_endpoint(db_session):
    """Test the /names/correct endpoint."""
    # First, log in to get a token
    login_data = {
        "username": "test@example.com",
        "password": "testpass123"
    }
    response = client.post("/auth/login", data=login_data)
    assert response.status_code == 200
    token = response.json()["access_token"]
    
    # Test with a valid name
    response = client.post(
        "/names/correct",
        json={"name": "Krisna", "lang_hint": "hi", "include_audio": False},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["corrected_name"] == "Krishna"
    assert data["confidence"] > 0.8
    
    # Test with no match
    response = client.post(
        "/names/correct",
        json={"name": "Nonexistentname", "lang_hint": "en", "include_audio": False},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["corrected_name"] == "Nonexistentname"
    assert data["confidence"] == 0.0

def test_search_endpoint(db_session):
    """Test the /names/search/ endpoint."""
    # First, log in to get a token
    login_data = {
        "username": "test@example.com",
        "password": "testpass123"
    }
    response = client.post("/auth/login", data=login_data)
    assert response.status_code == 200
    token = response.json()["access_token"]
    
    # Test search
    response = client.get(
        "/names/search/",
        params={"query": "Kris", "limit": 5},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) > 0
    assert any(r["canonical_name_en"] == "Krishna" for r in data["results"])
    
    # Test with language filter
    response = client.get(
        "/names/search/",
        params={"query": "Alex", "language": "hi"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) == 0  # No Alex in Hindi names
