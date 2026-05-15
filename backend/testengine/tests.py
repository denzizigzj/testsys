from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User


class AuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.teacher = User.objects.create_user(
            username="teacher1",
            email="teacher@test.com",
            password="TestPass123",
            role="teacher",
        )
        self.student = User.objects.create_user(
            username="student1",
            email="student@test.com",
            password="TestPass123",
            role="student",
        )

    def test_register_success(self):
        url = reverse("register")
        data = {
            "username": "newuser",
            "email": "new@test.com",
            "password": "NewPass123",
            "password_confirm": "NewPass123",
            "role": "student",
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(username="newuser").exists())

    def test_register_password_mismatch(self):
        url = reverse("register")
        data = {
            "username": "newuser",
            "email": "new@test.com",
            "password": "NewPass123",
            "password_confirm": "DifferentPass1",
            "role": "student",
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_weak_password(self):
        url = reverse("register")
        data = {
            "username": "newuser",
            "email": "new@test.com",
            "password": "weak",
            "password_confirm": "weak",
            "role": "student",
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_success(self):
        url = reverse("login")
        data = {"email": "teacher@test.com", "password": "TestPass123"}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_login_wrong_password(self):
        url = reverse("login")
        data = {"email": "teacher@test.com", "password": "WrongPass1"}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_authenticated(self):
        url = reverse("me")
        self.client.force_authenticate(user=self.teacher)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "teacher1")
        self.assertIn("created_at", response.data)

    def test_me_unauthenticated(self):
        url = reverse("me")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class TestEngineTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.teacher = User.objects.create_user(
            username="teacher1",
            email="teacher@test.com",
            password="TestPass123",
            role="teacher",
        )
        self.student = User.objects.create_user(
            username="student1",
            email="student@test.com",
            password="TestPass123",
            role="student",
        )

    def test_create_test_as_teacher(self):
        self.client.force_authenticate(user=self.teacher)
        url = reverse("create-test")
        data = {"title": "My Test", "time_limit_minutes": 30}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("draft_id", response.data)

    def test_create_test_as_student_forbidden(self):
        self.client.force_authenticate(user=self.student)
        url = reverse("create-test")
        data = {"title": "My Test"}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_publish_empty_draft(self):
        self.client.force_authenticate(user=self.teacher)
        # Create empty draft
        from testengine.models import TestDraft
        draft = TestDraft.objects.create(teacher=self.teacher, title="Empty")
        url = reverse("publish-draft", kwargs={"draft_id": draft.id})
        response = self.client.post(url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_student_cannot_access_teacher_endpoints(self):
        self.client.force_authenticate(user=self.student)
        url = reverse("teacher-my-tests")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
