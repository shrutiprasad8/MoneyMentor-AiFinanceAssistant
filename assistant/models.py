from django.db import models
from django.contrib.auth.models import User


class AssistantMessage(models.Model):
    ROLE_CHOICES = (
        ('user', 'User'),
        ('assistant', 'Assistant'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='assistant_messages')
    role = models.CharField(max_length=16, choices=ROLE_CHOICES)
    content = models.TextField()
    input_mode = models.CharField(max_length=16, default='text')
    actions_json = models.TextField(default='[]', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'{self.user.username} ({self.role}): {self.content[:40]}'
