# villa/mpesa/utils.py
import requests
import base64
from datetime import datetime
from django.conf import settings
import json

class MpesaGateway:
    def __init__(self):
        self.consumer_key = getattr(settings, 'MPESA_CONSUMER_KEY', 'LQost6BhC09UpLKaYjbRunq3IZN1ylfzHzI8tz47jxlaVHvI')
        self.consumer_secret = getattr(settings, 'MPESA_CONSUMER_SECRET', 'Kn2l7P0mCnFAJAi7KdOMsIRkpAsH698PBLbhG5EqVRc7CY27pv6d0U96hEhmByo6')
        self.shortcode = getattr(settings, 'MPESA_SHORTCODE', '174379')
        self.passkey = getattr(settings, 'MPESA_PASSKEY', 'bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919')
        self.environment = getattr(settings, 'MPESA_ENVIRONMENT', 'sandbox')
        
    def get_access_token(self):
        """Get M-Pesa access token"""
        if self.environment == 'sandbox':
            url = 'https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials'
        else:
            url = 'https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials'
        
        try:
            response = requests.get(url, auth=(self.consumer_key, self.consumer_secret), timeout=30)
            response.raise_for_status()
            data = response.json()
            return data.get('access_token')
        except requests.exceptions.Timeout:
            print("M-Pesa: Timeout getting access token")
            return None
        except requests.RequestException as e:
            print(f"M-Pesa Access Token Error: {e}")
            print(f"Response: {getattr(e, 'response', 'No response')}")
            return None
        except json.JSONDecodeError:
            print("M-Pesa: Invalid JSON in access token response")
            return None

    def test_authentication(self):
        """Test if M-Pesa authentication works"""
        print("=== Testing M-Pesa Authentication ===")
        print(f"Consumer Key: {self.consumer_key[:10]}...")
        print(f"Consumer Secret: {self.consumer_secret[:10]}...")
        print(f"Shortcode: {self.shortcode}")
        print(f"Environment: {self.environment}")
        
        access_token = self.get_access_token()
        if access_token:
            print("✅ Authentication SUCCESSFUL")
            print(f"Access Token: {access_token[:50]}...")
            return True
        else:
            print("❌ Authentication FAILED")
            return False
    
    def stk_push(self, phone_number, amount, account_reference, transaction_desc):
        """Initiate STK push"""
        print(f"=== M-Pesa STK Push Started ===")
        print(f"Phone: {phone_number}, Amount: {amount}, Env: {self.environment}")
        
        access_token = self.get_access_token()
        if not access_token:
            print("❌ FAILED: No access token")
            return {'error': 'Failed to get access token'}
        
        print(f"✅ Access token obtained: {access_token[:20]}...")
        
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        password = base64.b64encode(
            f"{self.shortcode}{self.passkey}{timestamp}".encode()
        ).decode()
        
        # Use a valid, accessible callback URL
        callback_url = getattr(settings, 'MPESA_CALLBACK_URL', 'https://darajambili.herokuapp.com/callback')
        
        payload = {
            "BusinessShortCode": self.shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": int(amount),
            "PartyA": phone_number,
            "PartyB": self.shortcode,
            "PhoneNumber": phone_number,
            "CallBackURL": callback_url,
            "AccountReference": account_reference[:12],
            "TransactionDesc": transaction_desc[:13]
        }
        
        url = 'https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest'
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        print(f"📤 Sending STK Push to: {url}")
        print(f"📦 Payload: {json.dumps(payload, indent=2)}")
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            print(f"📥 Response Status: {response.status_code}")
            print(f"📥 Response Headers: {dict(response.headers)}")
            print(f"📥 Response Content: {response.text}")
            
            response.raise_for_status()
            response_data = response.json()
            
            print(f"✅ STK Push Response: {json.dumps(response_data, indent=2)}")
            return response_data
            
        except requests.exceptions.Timeout:
            print("❌ Request timeout")
            return {'error': 'Request timeout'}
        except requests.RequestException as e:
            print(f"❌ Request Error: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"❌ Error Response: {e.response.text}")
            return {'error': f'Request failed: {str(e)}'}
        except json.JSONDecodeError as e:
            print(f"❌ JSON Decode Error: {e}")
            return {'error': 'Invalid JSON response from M-Pesa'}