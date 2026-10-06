from django import forms
from .models import CertificationCategory
from .models import Guideline
from .models import CaseStudy

# Category metadata form
class CategoryForm(forms.ModelForm):
    class Meta:
        model = CertificationCategory
        fields = ['code', 'title', 'description']

# Guideline metadata form
class GuidelineForm(forms.ModelForm):
    class Meta:
        model = Guideline
        fields = ['title', 'description', 'category', 'certification']
        
# Case study metadata form
class CaseStudyForm(forms.ModelForm):
    class Meta:
        model = CaseStudy
        fields = ['title','incident','decision','certification','lesson']

from .models import ContentReport

# Public violation report form
class ContentReportForm(forms.ModelForm):
    class Meta:
        model = ContentReport
        fields = ['movie_name', 'guideline', 'violation_description']

# Admin report review form
class AdminReviewForm(forms.ModelForm):
    class Meta:
        model = ContentReport
        fields = ['status', 'admin_note']

from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import Script, ScriptCall

User = get_user_model()

# Creator signup form
class UserSignupForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email')
        
    # Save user with creator role
    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'user'
        if commit:
            user.save()
        return user

# Role-based login form
class UnifiedLoginForm(AuthenticationForm):
    role = forms.ChoiceField(choices=User.ROLE_CHOICES, required=True)
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Email'

# Script submission form
class ScriptSubmissionForm(forms.ModelForm):
    class Meta:
        model = Script
        fields = ['title', 'genre', 'description', 'file', 'target_user']
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['target_user'].queryset = User.objects.filter(role__in=['producer', 'actor'])
        self.fields['target_user'].label = 'Submit To (Producer/Actor)'

# Producer script call form
class ScriptCallForm(forms.ModelForm):
    class Meta:
        model = ScriptCall
        fields = ['title', 'genre', 'description']
