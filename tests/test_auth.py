import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from fastapi import status

from app.main import app
from app.db.base import Base, get_db
from app.models import User, UserRole
from app.core.security import get_password_hash
from app.core.config import settings

# Test client
client = TestClient(app)

# Test data
TEST_USER = {
    "email": "test@example.com",
    "password": "testpass123",
    "full_name": "Test User"
}

TEST_USER_2 = {
    "email": "test2@example.com",
    "password": "testpass123",
    "full_name": "Test User 2"
}

# Fixtures
@pytest.fixture(scope="module")
def db_session():
    # Set up test database
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    
    SQLALCHEMY_DATABASE_URL = "sqlite:///./test_auth.db"
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    # Create tables
    Base.metadata.create_all(bind=engine)
    
    # Create a test session
    db = TestingSessionLocal()
    
    # Create a test user
    test_user = User(
        email=TEST_USER["email"],
        hashed_password=get_password_hash(TEST_USER["password"]),
        full_name=TEST_USER["full_name"],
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
def test_register_user():
    """Test user registration."""
    # Test successful registration
    response = client.post(
        "/auth/signup",
        json={
            "email": "newuser@example.com",
            "password": "newpass123",
            "full_name": "New User"
        }
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    
    # Test duplicate email
    response = client.post(
        "/auth/signup",
        json={
            "email": "newuser@example.com",
            "password": "newpass123",
            "full_name": "Duplicate User"
        }
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "Email already registered" in response.json()["detail"]
    
    # Test invalid email
    response = client.post(
        "/auth/signup",
        json={
            "email": "invalid-email",
            "password": "pass123",
            "full_name": "Invalid User"
        }
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

def test_login():
    """Test user login."""
    # Test successful login
    response = client.post(
        "/auth/login",
        data={
            "username": TEST_USER["email"],
            "password": TEST_USER["password"]
        }
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    
    # Test invalid password
    response = client.post(
        "/auth/login",
        data={
            "username": TEST_USER["email"],
            "password": "wrongpassword"
        }
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Incorrect email or password" in response.json()["detail"]
    
    # Test non-existent user
    response = client.post(
        "/auth/login",
        data={
            "username": "nonexistent@example.com",
            "password": "somepassword"
        }
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Incorrect email or password" in response.json()["detail"]

def test_refresh_token():
    """Test token refresh."""
    # First, log in to get a refresh token
    login_response = client.post(
        "/auth/login",
        data={
            "username": TEST_USER["email"],
            "password": TEST_USER["password"]
        }
    )
    refresh_token = login_response.json()["refresh_token"]
    
    # Test successful token refresh
    response = client.post(
        "/auth/refresh-token",
        json={"refresh_token": refresh_token}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    
    # Test invalid refresh token
    response = client.post(
        "/auth/refresh-token",
        json={"refresh_token": "invalid-refresh-token"}
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED

def test_protected_endpoint():
    """Test access to protected endpoints."""
    # First, log in to get a token
    login_response = client.post(
        "/auth/login",
        data={
            "username": TEST_USER["email"],
            "password": TEST_USER["password"]
        }
    )
    token = login_response.json()["access_token"]
    
    # Test access with valid token
    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["email"] == TEST_USER["email"]
    assert "hashed_password" not in data
    
    # Test access with invalid token
    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer invalid-token"}
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    # Test access without token
    response = client.get("/auth/me")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED

# Note: Google OAuth tests would typically require mocking the Google API responses
# and are more complex to implement in an integration test.
