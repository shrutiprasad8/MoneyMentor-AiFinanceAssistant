import json
import re
import ssl

from django.contrib import auth, messages
from django.contrib.auth.models import User
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views import View

from MoneyMentor.vercel_sync import set_account_cookie
from .utils import account_activation_token

ssl._create_default_https_context = ssl._create_unverified_context


class EmailValidationView(View):
    def post(self, request):
        data = json.loads(request.body)
        email = (data.get('email') or '').strip()
        if User.objects.filter(email__iexact=email).exists():
            return JsonResponse({'emailerror': 'Sorry, email is already in use'}, status=409)
        return JsonResponse({'email_valid': True})


class UsernameValidationView(View):
    def post(self, request):
        data = json.loads(request.body)
        username = (data.get('username') or '').strip()
        if not re.match(r'^[\w.@+-]+$', username):
            return JsonResponse(
                {'usernameerror': 'Username may only contain letters, numbers, and @/./+/-/_ characters'},
                status=400,
            )
        if User.objects.filter(username__iexact=username).exists():
            return JsonResponse({'usernameerror': 'Sorry, username is already taken'}, status=409)
        return JsonResponse({'username_valid': True})


class RegistrationView(View):
    def get(self, request):
        return render(request, 'authentication/register.html')

    def post(self, request):
        username = (request.POST.get('username') or '').strip()
        email = (request.POST.get('email') or '').strip()
        password = request.POST.get('password') or ''
        context = {
            'fieldValues': {'username': username, 'email': email}
        }
        if not username or not email or not password:
            messages.error(request, 'Please fill in all fields')
            return render(request, 'authentication/register.html', context)

        try:
            with transaction.atomic():
                if User.objects.filter(username__iexact=username).exists():
                    messages.error(request, 'Username already taken, please choose another')
                    return render(request, 'authentication/register.html', context)
                if User.objects.filter(email__iexact=email).exists():
                    messages.error(request, 'Email already in use, please choose another')
                    return render(request, 'authentication/register.html', context)
                if len(password) < 6:
                    messages.error(request, 'Password too short (minimum 6 characters)')
                    return render(request, 'authentication/register.html', context)

                user = User.objects.create_user(username=username, email=email)
                user.set_password(password)
                user.is_active = True
                user.save()

                auth.login(request, user)
                messages.success(request, f'Welcome, {user.username}! Your account has been created.')
                response = redirect('dashboard')
                return set_account_cookie(response, user)
        except Exception as e:
            messages.error(request, 'Error Occurred: ' + str(e))
        return render(request, 'authentication/register.html', context)


class LoginView(View):
    def get(self, request):
        return render(request, 'authentication/login.html')

    def post(self, request):
        raw_identifier = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        context = {'fieldValues': {'username': raw_identifier}}

        if raw_identifier and password:
            user = auth.authenticate(username=raw_identifier, password=password)
            if user is None:
                matched_user = (
                    User.objects.filter(username__iexact=raw_identifier).first()
                    or User.objects.filter(email__iexact=raw_identifier).first()
                )
                if matched_user:
                    user = auth.authenticate(username=matched_user.username, password=password)

            if user:
                if user.is_active:
                    auth.login(request, user)
                    messages.success(request, f'Welcome, {user.username} you are now logged in')
                    response = redirect('dashboard')
                    return set_account_cookie(response, user)
                messages.error(request, 'Account is not active, Please check your email')
                return render(request, 'authentication/login.html', context)

            messages.error(request, 'Invalid credentials, try again')
            return render(request, 'authentication/login.html', context)

        messages.error(request, 'Please fill all fields')
        return render(request, 'authentication/login.html', context)


class VerificationView(View):
    def get(self, request, uidb64, token):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)

            if not account_activation_token.check_token(user, token):
                return redirect('login')

            if not user.is_active:
                user.is_active = True
                user.save()
                messages.success(request, 'Account activated Successfully')
        except Exception:
            pass
        return redirect('login')


class LogoutView(View):
    def get(self, request):
        if request.user.is_authenticated:
            auth.logout(request)
            messages.success(request, 'You have been logged out')
        return redirect('login')
