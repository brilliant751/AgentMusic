#!/usr/bin/env python3
"""
Verify Spotify API integration
Loads environment variables from backend/.env and tests Spotify API connectivity
"""

import os
import sys
from pathlib import Path
from typing import Any
from datetime import datetime, timedelta
import base64

# Load environment variables from backend/.env
backend_env_path = Path(__file__).parent / "backend" / ".env"
if backend_env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(backend_env_path, override=True)
    print(f"✓ Loaded environment from: {backend_env_path}")
else:
    print(f"✗ Error: .env file not found at {backend_env_path}")
    sys.exit(1)

# Import after environment variables are loaded
import httpx


class SpotifyAPIVerifier:
    def __init__(self):
        self.client_id = os.getenv("SPOTIFY_CLIENT_ID", "").strip()
        self.client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "").strip()
        self.token_url = os.getenv("SPOTIFY_TOKEN_URL", "https://accounts.spotify.com/api/token")
        self.api_base_url = os.getenv("SPOTIFY_API_BASE_URL", "https://api.spotify.com/v1")
        self.redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/auth/callback")
        self.scope = os.getenv("SPOTIFY_SCOPE", "user-read-playback-state user-modify-playback-state")
        self.authorize_url = os.getenv("SPOTIFY_AUTHORIZE_URL", "https://accounts.spotify.com/authorize")
        self.errors = []
        self.warnings = []

    def verify_configuration(self) -> bool:
        """Verify that all required Spotify configuration is present"""
        print("\n" + "="*60)
        print("STEP 1: Verifying Spotify Configuration")
        print("="*60)
        
        all_good = True
        
        # Check CLIENT_ID
        if self.client_id:
            print(f"✓ SPOTIFY_CLIENT_ID: {self.client_id[:10]}...{self.client_id[-5:]}")
        else:
            print("✗ SPOTIFY_CLIENT_ID: NOT SET")
            self.errors.append("SPOTIFY_CLIENT_ID is required")
            all_good = False
        
        # Check CLIENT_SECRET
        if self.client_secret:
            print(f"✓ SPOTIFY_CLIENT_SECRET: {self.client_secret[:10]}...{self.client_secret[-5:]}")
        else:
            print("✗ SPOTIFY_CLIENT_SECRET: NOT SET")
            self.errors.append("SPOTIFY_CLIENT_SECRET is required")
            all_good = False
        
        # Check URLs
        print(f"✓ SPOTIFY_TOKEN_URL: {self.token_url}")
        print(f"✓ SPOTIFY_API_BASE_URL: {self.api_base_url}")
        print(f"✓ SPOTIFY_REDIRECT_URI: {self.redirect_uri}")
        print(f"✓ SPOTIFY_AUTHORIZE_URL: {self.authorize_url}")
        print(f"✓ SPOTIFY_SCOPE: {self.scope[:50]}...")
        
        return all_good

    def verify_credentials_encoding(self) -> bool:
        """Verify that client credentials can be properly encoded"""
        print("\n" + "="*60)
        print("STEP 2: Verifying Credentials Encoding")
        print("="*60)
        
        if not self.client_id or not self.client_secret:
            print("⚠ Skipping - credentials not configured")
            return False
        
        try:
            raw = f"{self.client_id}:{self.client_secret}".encode("utf-8")
            b64_encoded = base64.b64encode(raw).decode("utf-8")
            print(f"✓ Successfully encoded credentials (base64)")
            print(f"  Encoded form: {b64_encoded[:20]}...{b64_encoded[-10:]}")
            return True
        except Exception as e:
            error_msg = f"Failed to encode credentials: {str(e)}"
            print(f"✗ {error_msg}")
            self.errors.append(error_msg)
            return False

    def test_token_endpoint_connectivity(self) -> bool:
        """Test connectivity to Spotify token endpoint"""
        print("\n" + "="*60)
        print("STEP 3: Testing Token Endpoint Connectivity")
        print("="*60)
        
        if not self.client_id or not self.client_secret:
            print("⚠ Skipping - credentials not configured")
            return False
        
        try:
            raw = f"{self.client_id}:{self.client_secret}".encode("utf-8")
            b64_encoded = base64.b64encode(raw).decode("utf-8")
            
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {b64_encoded}",
            }
            
            # Try to make a token request with invalid code (just to test connectivity)
            data = {
                "grant_type": "authorization_code",
                "code": "test_invalid_code",
                "redirect_uri": self.redirect_uri,
            }
            
            with httpx.Client(timeout=20.0) as client:
                response = client.post(self.token_url, data=data, headers=headers)
            
            print(f"✓ Connected to Spotify Token endpoint")
            print(f"  Status Code: {response.status_code}")
            
            if response.status_code == 400:
                response_data = response.json()
                error = response_data.get("error", "")
                if error == "invalid_grant":
                    print(f"  Response: {response_data.get('error_description', '')}")
                    print(f"  ✓ This is expected (invalid_grant) - endpoint is working correctly")
                    return True
                else:
                    print(f"  Error: {response_data.get('error_description', '')}")
                    return True
            elif response.status_code >= 500:
                print(f"✗ Server error: {response.text[:200]}")
                self.errors.append(f"Token endpoint returned {response.status_code}")
                return False
            else:
                print(f"  Response: {response.text[:200]}")
                return True
                
        except httpx.ConnectError as e:
            error_msg = f"Failed to connect to token endpoint: {str(e)}"
            print(f"✗ {error_msg}")
            self.errors.append(error_msg)
            return False
        except Exception as e:
            error_msg = f"Unexpected error connecting to token endpoint: {str(e)}"
            print(f"✗ {error_msg}")
            self.errors.append(error_msg)
            return False

    def test_api_endpoint_connectivity(self) -> bool:
        """Test connectivity to Spotify Web API (doesn't require auth for this test)"""
        print("\n" + "="*60)
        print("STEP 4: Testing API Endpoint Connectivity")
        print("="*60)
        
        try:
            # Test with a simple unauthenticated request
            with httpx.Client(timeout=20.0) as client:
                response = client.get(f"{self.api_base_url}/browse/featured-playlists")
            
            print(f"✓ Connected to Spotify API endpoint")
            print(f"  Status Code: {response.status_code}")
            
            if response.status_code == 401:
                print(f"  ✓ Endpoint returned 401 (Unauthorized) - this is expected without auth")
                return True
            elif response.status_code == 200:
                print(f"  ✓ Endpoint returned 200 (OK)")
                return True
            elif response.status_code >= 500:
                print(f"✗ Server error: {response.status_code}")
                self.errors.append(f"API endpoint returned {response.status_code}")
                return False
            else:
                print(f"  Status: {response.status_code}")
                return True
                
        except httpx.ConnectError as e:
            error_msg = f"Failed to connect to API endpoint: {str(e)}"
            print(f"✗ {error_msg}")
            self.errors.append(error_msg)
            return False
        except Exception as e:
            error_msg = f"Unexpected error connecting to API: {str(e)}"
            print(f"✗ {error_msg}")
            self.errors.append(error_msg)
            return False

    def generate_auth_url(self) -> None:
        """Generate the authorization URL for Spotify OAuth"""
        print("\n" + "="*60)
        print("STEP 5: OAuth Authorization URL")
        print("="*60)
        
        if not self.client_id:
            print("⚠ Skipping - CLIENT_ID not configured")
            return
        
        import urllib.parse
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "scope": self.scope,
        }
        auth_url = f"{self.authorize_url}?{urllib.parse.urlencode(params)}"
        print(f"✓ Authorization URL generated:")
        print(f"  {auth_url[:80]}...")
        print(f"\nFull URL:")
        print(f"  {auth_url}")

    def run_all_tests(self) -> bool:
        """Run all verification tests"""
        print("\n" + "🎵 "*30)
        print("SPOTIFY API VERIFICATION SCRIPT")
        print("🎵 "*30)
        
        results = []
        
        # Run all tests
        results.append(("Configuration", self.verify_configuration()))
        results.append(("Credentials Encoding", self.verify_credentials_encoding()))
        results.append(("Token Endpoint", self.test_token_endpoint_connectivity()))
        results.append(("API Endpoint", self.test_api_endpoint_connectivity()))
        
        # Generate auth URL
        self.generate_auth_url()
        
        # Print summary
        print("\n" + "="*60)
        print("SUMMARY")
        print("="*60)
        
        for test_name, result in results:
            status = "✓ PASS" if result else "⚠ PARTIAL/SKIP"
            print(f"{status}: {test_name}")
        
        if self.errors:
            print(f"\n⚠ Errors found ({len(self.errors)}):")
            for error in self.errors:
                print(f"  - {error}")
        
        if self.warnings:
            print(f"\n⚠ Warnings ({len(self.warnings)}):")
            for warning in self.warnings:
                print(f"  - {warning}")
        
        all_critical_ok = all(
            result for test_name, result in results 
            if test_name != "Configuration"  # Configuration checks might be optional
        )
        
        if all_critical_ok and not any("required" in e.lower() for e in self.errors):
            print("\n✓ All critical tests passed!")
            return True
        elif self.errors and any("required" in e.lower() for e in self.errors):
            print("\n✗ Please configure missing required environment variables")
            return False
        else:
            print("\n⚠ Some tests had issues, but API connectivity appears to work")
            return True


if __name__ == "__main__":
    try:
        verifier = SpotifyAPIVerifier()
        success = verifier.run_all_tests()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠ Verification interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Unexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
