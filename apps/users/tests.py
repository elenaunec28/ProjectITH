from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.core.test_utils import DEFAULT_PASSWORD, create_user

User = get_user_model()


class RegisterTests(APITestCase):

    def setUp(self):
        self.url = reverse('register')
        self.data = {
            'email': 'Boris@Mail.de',
            'username': 'boris',
            'first_name': 'Boris',
            'last_name': 'Weber',
            'password': DEFAULT_PASSWORD,
            'password_confirm': DEFAULT_PASSWORD,
        }

    def test_register_success(self):
        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn('password', response.data)
        user = User.objects.get(username='boris')
        self.assertEqual(user.email, 'boris@mail.de')
        self.assertTrue(user.check_password(DEFAULT_PASSWORD))

    def test_passwords_do_not_match(self):
        self.data['password_confirm'] = 'OtherPass123!'
        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password_confirm', response.data)

    def test_password_too_similar_to_username(self):
        self.data['username'] = 'borisweber'
        self.data['password'] = self.data['password_confirm'] = 'borisweber'
        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', response.data)

    def test_email_must_be_unique_case_insensitive(self):
        create_user(email='boris@mail.de', username='other')
        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_username_must_be_unique_case_insensitive(self):
        create_user(email='other@mail.de', username='BORIS')
        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', response.data)


class LoginTests(APITestCase):

    def setUp(self):
        self.url = reverse('login')
        self.user = create_user()

    def test_login_with_email(self):
        response = self.client.post(self.url, {'email': 'anna@mail.de', 'password': DEFAULT_PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_login_email_is_case_insensitive(self):
        response = self.client.post(self.url, {'email': 'ANNA@mail.de', 'password': DEFAULT_PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_with_username_fails(self):
        response = self.client.post(self.url, {'email': 'anna', 'password': DEFAULT_PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_with_wrong_password_fails(self):
        response = self.client.post(self.url, {'email': 'anna@mail.de', 'password': 'wrong'})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class MeTests(APITestCase):

    def setUp(self):
        self.url = reverse('me')
        self.user = create_user()

    def test_me_requires_authentication(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_returns_current_user(self):
        self.client.force_authenticate(self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['email'], 'anna@mail.de')