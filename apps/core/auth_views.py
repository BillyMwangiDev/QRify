import secrets
from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.views import View
from apps.core.models import User, Organization


class SignupView(View):
    def get(self, request):
        if request.user.is_authenticated:
            return redirect('dashboard')
        return render(request, 'registration/signup.html')

    def post(self, request):
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()

        form_errors = {}

        if password1 != password2:
            form_errors['password'] = "Passwords don't match"
        elif len(password1) < 8:
            form_errors['password'] = "Password must be at least 8 characters"

        if not username:
            form_errors['username'] = "Username is required"
        elif User.objects.filter(username=username).exists():
            form_errors['username'] = "Username already exists"

        if not email:
            form_errors['email'] = "Email is required"
        elif User.objects.filter(email=email).exists():
            form_errors['email'] = "Email already registered"

        if form_errors:
            return render(request, 'registration/signup.html', {
                'form_errors': form_errors,
                'form_data': {
                    'username': username,
                    'email': email,
                    'first_name': first_name,
                    'last_name': last_name,
                },
            })

        # Create user
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password1,
            first_name=first_name,
            last_name=last_name,
        )

        # Auto-create an organization so the user can immediately create events
        org_name = f"{first_name or username}'s Organization"
        Organization.objects.create(
            name=org_name,
            owner=user,
            api_key=secrets.token_urlsafe(32),
        )

        # Mark user as organizer
        user.is_organizer = True
        user.save(update_fields=['is_organizer'])

        login(request, user)
        return redirect('dashboard')
