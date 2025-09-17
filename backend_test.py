import requests
import sys
from datetime import datetime, date, timedelta
import json

class MedicalClinicAPITester:
    def __init__(self, base_url="https://medbook-37.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}" if not endpoint.startswith('http') else endpoint
        test_headers = {'Content-Type': 'application/json'}
        
        if headers:
            test_headers.update(headers)
        
        if self.token:
            test_headers['Authorization'] = f'Bearer {self.token}'

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=test_headers, timeout=10)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    if isinstance(response_data, dict) and len(str(response_data)) < 200:
                        print(f"   Response: {response_data}")
                except:
                    pass
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_detail = response.json()
                    print(f"   Error: {error_detail}")
                except:
                    print(f"   Error: {response.text}")
                self.failed_tests.append(f"{name}: Expected {expected_status}, got {response.status_code}")

            return success, response.json() if response.content else {}

        except requests.exceptions.RequestException as e:
            print(f"❌ Failed - Network Error: {str(e)}")
            self.failed_tests.append(f"{name}: Network Error - {str(e)}")
            return False, {}
        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            self.failed_tests.append(f"{name}: Error - {str(e)}")
            return False, {}

    def test_root_endpoint(self):
        """Test the root API endpoint"""
        success, response = self.run_test(
            "Root API Endpoint",
            "GET",
            "",
            200
        )
        return success

    def test_login_doctor(self):
        """Test login with doctor credentials"""
        success, response = self.run_test(
            "Doctor Login",
            "POST",
            "auth/login",
            200,
            data={"username": "doctor", "password": "doctor123"}
        )
        if success and 'access_token' in response:
            self.token = response['access_token']
            print(f"   🔑 Token obtained for doctor")
            return True
        return False

    def test_login_secretary(self):
        """Test login with secretary credentials"""
        # Save current token
        old_token = self.token
        self.token = None
        
        success, response = self.run_test(
            "Secretary Login",
            "POST",
            "auth/login",
            200,
            data={"username": "secretary", "password": "secretary123"}
        )
        
        # Restore doctor token for other tests
        self.token = old_token
        return success

    def test_invalid_login(self):
        """Test login with invalid credentials"""
        success, response = self.run_test(
            "Invalid Login",
            "POST",
            "auth/login",
            401,
            data={"username": "invalid", "password": "invalid"}
        )
        return success

    def test_get_current_user(self):
        """Test getting current user info"""
        if not self.token:
            print("❌ No token available for user info test")
            return False
            
        success, response = self.run_test(
            "Get Current User",
            "GET",
            "auth/me",
            200
        )
        return success

    def test_create_appointment(self):
        """Test creating a new appointment"""
        # Use tomorrow's date
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        
        appointment_data = {
            "patient_name": "Test Patient",
            "patient_email": "test@example.com",
            "patient_phone": "+1234567890",
            "appointment_date": tomorrow,
            "appointment_time": "10:00",
            "consultation_type": "General Consultation",
            "notes": "Test appointment"
        }
        
        success, response = self.run_test(
            "Create Appointment",
            "POST",
            "appointments",
            200,
            data=appointment_data
        )
        
        if success and 'id' in response:
            self.appointment_id = response['id']
            print(f"   📅 Appointment created with ID: {self.appointment_id}")
            return True
        return False

    def test_duplicate_appointment(self):
        """Test creating duplicate appointment (should fail)"""
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        
        appointment_data = {
            "patient_name": "Another Patient",
            "patient_email": "another@example.com", 
            "patient_phone": "+1234567891",
            "appointment_date": tomorrow,
            "appointment_time": "10:00",  # Same time as previous test
            "consultation_type": "Follow-up Consultation"
        }
        
        success, response = self.run_test(
            "Duplicate Appointment (Should Fail)",
            "POST",
            "appointments",
            400,
            data=appointment_data
        )
        return success

    def test_get_available_slots(self):
        """Test getting available time slots"""
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        
        success, response = self.run_test(
            "Get Available Slots",
            "GET",
            f"appointments/available-slots?date={tomorrow}",
            200
        )
        
        if success and 'available_slots' in response:
            slots = response['available_slots']
            print(f"   🕐 Found {len(slots)} available slots")
            # Check that 10:00 is not available (booked in previous test)
            if "10:00" not in slots:
                print(f"   ✅ Slot blocking working - 10:00 is correctly unavailable")
            else:
                print(f"   ⚠️  Slot blocking may not be working - 10:00 still available")
        
        return success

    def test_get_dashboard_appointments(self):
        """Test getting all appointments (requires authentication)"""
        if not self.token:
            print("❌ No token available for dashboard test")
            return False
            
        success, response = self.run_test(
            "Get Dashboard Appointments",
            "GET",
            "dashboard/appointments",
            200
        )
        
        if success and isinstance(response, list):
            print(f"   📋 Found {len(response)} appointments in dashboard")
        
        return success

    def test_update_appointment(self):
        """Test updating appointment status"""
        if not self.token:
            print("❌ No token available for appointment update")
            return False
            
        if not hasattr(self, 'appointment_id'):
            print("❌ No appointment ID available for update test")
            return False
            
        update_data = {
            "status": "confirmed",
            "notes": "Appointment confirmed by test"
        }
        
        success, response = self.run_test(
            "Update Appointment Status",
            "PUT",
            f"dashboard/appointments/{self.appointment_id}",
            200,
            data=update_data
        )
        return success

    def test_contact_form(self):
        """Test contact form submission"""
        contact_data = {
            "name": "Test User",
            "email": "testuser@example.com",
            "subject": "Test Contact",
            "message": "This is a test message from the API test suite."
        }
        
        success, response = self.run_test(
            "Submit Contact Form",
            "POST",
            "contact",
            200,
            data=contact_data
        )
        return success

    def test_unauthorized_access(self):
        """Test accessing protected endpoints without token"""
        # Save current token
        old_token = self.token
        self.token = None
        
        success, response = self.run_test(
            "Unauthorized Dashboard Access",
            "GET",
            "dashboard/appointments",
            401
        )
        
        # Restore token
        self.token = old_token
        return success

def main():
    print("🏥 Medical Clinic API Testing Suite")
    print("=" * 50)
    
    tester = MedicalClinicAPITester()
    
    # Test sequence
    tests = [
        ("Root Endpoint", tester.test_root_endpoint),
        ("Doctor Login", tester.test_login_doctor),
        ("Secretary Login", tester.test_login_secretary),
        ("Invalid Login", tester.test_invalid_login),
        ("Current User Info", tester.test_get_current_user),
        ("Create Appointment", tester.test_create_appointment),
        ("Duplicate Appointment", tester.test_duplicate_appointment),
        ("Available Slots", tester.test_get_available_slots),
        ("Dashboard Appointments", tester.test_get_dashboard_appointments),
        ("Update Appointment", tester.test_update_appointment),
        ("Contact Form", tester.test_contact_form),
        ("Unauthorized Access", tester.test_unauthorized_access),
    ]
    
    print(f"\n🚀 Running {len(tests)} API tests...\n")
    
    for test_name, test_func in tests:
        try:
            test_func()
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {str(e)}")
            tester.failed_tests.append(f"{test_name}: Exception - {str(e)}")
    
    # Print final results
    print("\n" + "=" * 50)
    print("📊 TEST RESULTS SUMMARY")
    print("=" * 50)
    print(f"Tests Run: {tester.tests_run}")
    print(f"Tests Passed: {tester.tests_passed}")
    print(f"Tests Failed: {tester.tests_run - tester.tests_passed}")
    print(f"Success Rate: {(tester.tests_passed/tester.tests_run)*100:.1f}%")
    
    if tester.failed_tests:
        print(f"\n❌ FAILED TESTS:")
        for i, failure in enumerate(tester.failed_tests, 1):
            print(f"   {i}. {failure}")
    else:
        print(f"\n✅ ALL TESTS PASSED!")
    
    print("\n🔔 Check backend logs for mock email notifications")
    
    return 0 if tester.tests_passed == tester.tests_run else 1

if __name__ == "__main__":
    sys.exit(main())