from django.db import models
from django.contrib.auth.models import AbstractUser


# Indexed search keywords
class SearchContent(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    module = models.CharField(max_length=50)  # Categories / Guidelines / Case Studies

    def __str__(self):
        return self.title


# CBFC certification rating categories
class CertificationCategory(models.Model):
    code = models.CharField(max_length=5)
    title = models.CharField(max_length=100)
    description = models.TextField()
    certification = models.CharField(max_length=50, default="U")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


# Rating evaluation guidelines
class Guideline(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=100)  # eg: Violence, Language, Horror
    certification = models.CharField(max_length=50)  # U / UA / A
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


# Precedent certification case studies
class CaseStudy(models.Model):
    title = models.CharField(max_length=200)
    incident = models.TextField()
    decision = models.TextField()
    lesson = models.TextField()
    certification = models.CharField(max_length=50, default="U")
    created_at = models.DateTimeField(auto_now_add=True)


# Steps in CBFC process timeline
class TimelineStep(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    authority = models.CharField(max_length=200)
    time_required = models.CharField(max_length=100)

    def __str__(self):
        return self.title


# Log query count for searches
class SearchLog(models.Model):
    query = models.CharField(max_length=200)
    count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.query


# Compliance evaluation results
class ComplianceResult(models.Model):
    """Stores compliance checklist results for each self-check submission."""
    violence = models.CharField(max_length=20)
    language = models.CharField(max_length=20)
    substance = models.CharField(max_length=20)
    suggested_category = models.CharField(max_length=10)   # U / UA / A
    passed_conditions = models.TextField()                  # JSON list of passed rule IDs
    violated_conditions = models.TextField()                # JSON list of violated rule IDs
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'compliance_results'

    def __str__(self):
        return f"ComplianceResult [{self.suggested_category}] @ {self.created_at:%Y-%m-%d %H:%M}"

# Guideline violation reports
class ContentReport(models.Model):
    movie_name = models.CharField(max_length=200)
    guideline = models.ForeignKey(Guideline, on_delete=models.CASCADE)
    violation_description = models.TextField()
    status = models.CharField(max_length=50, default="Pending")
    admin_note = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.movie_name} - {self.status}"

# Self check prediction logs
class AnalysisLog(models.Model):
    violence_level = models.CharField(max_length=50)
    language_level = models.CharField(max_length=50)
    substance_level = models.CharField(max_length=50)
    predicted_rating = models.CharField(max_length=10)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Analytic: {self.predicted_rating} on {self.created_at:%Y-%m-%d}"

# Custom user model with roles
class User(AbstractUser):
    ROLE_CHOICES = (
        ('user', 'User (Creator)'),
        ('admin', 'Admin'),
        ('producer', 'Producer'),
        ('actor', 'Actor'),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')
    email = models.EmailField(unique=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'role']

# Submitted screenplay model
class Script(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('interested', 'Interested'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('meeting scheduled', 'Meeting Scheduled')
    )
    title = models.CharField(max_length=200)
    genre = models.CharField(max_length=100)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    uploader = models.ForeignKey(User, on_delete=models.CASCADE, related_name='scripts')
    file = models.FileField(upload_to='scripts/', null=True, blank=True)
    target_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='received_scripts')
    
    # Actor/Target logic Booleans
    is_read = models.BooleanField(default=False)
    actor_interest = models.BooleanField(default=False)
    meeting_requested = models.BooleanField(default=False)

    feedback = models.TextField(blank=True, null=True) # DEPRECATED, kept for backwards compatibility
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.status})"

# Confirmed narration meetings
class Meeting(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
    )
    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name='meetings')
    actor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='actor_meetings')
    creator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='creator_meetings')
    meeting_date = models.DateField()
    meeting_time = models.TimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.script.title} - Actor: {self.actor.email} - Creator: {self.creator.email} ({self.status})"

# Interaction and message history
class ScriptAction(models.Model):
    ACTION_CHOICES = (
        ('message', 'Message'),
        ('interest', 'Interest Expressed'),
        ('meeting_request', 'Meeting Request'),
        ('meeting_confirmed', 'Meeting Confirmed'),
        ('meeting_rejected', 'Meeting Rejected')
    )
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('rejected', 'Rejected')
    )

    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name='actions')
    actor_or_producer = models.ForeignKey(User, on_delete=models.CASCADE)
    meeting = models.ForeignKey(Meeting, on_delete=models.SET_NULL, null=True, blank=True, related_name='actions')
    action_type = models.CharField(max_length=20, choices=ACTION_CHOICES, default='message')
    message_text = models.TextField(blank=True, null=True)
    meeting_date = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.action_type} on {self.script.title} by {self.actor_or_producer.email}"

# Producer script calls
class ScriptCall(models.Model):
    producer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='script_calls')
    title = models.CharField(max_length=200)
    genre = models.CharField(max_length=100)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title
