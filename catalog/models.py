from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class Position(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Developer(AbstractUser):
    position = models.ForeignKey(
        Position,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="developers",
    )

    class Meta:
        verbose_name = "developer"
        verbose_name_plural = "developers"
        ordering = ["username"]

    def __str__(self):
        return f"{self.username} ({self.first_name} {self.last_name})"


class Project(models.Model):
    class StatusChoices(models.TextChoices):
        ACTIVE = "active", "Active"
        ON_HOLD = "on_hold", "On Hold"
        COMPLETED = "completed", "Completed"

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="projects",
    )
    status = models.CharField(
        max_length=20,
        choices=StatusChoices.choices,
        default=StatusChoices.ACTIVE,
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Task(models.Model):
    class PriorityChoices(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    class StatusChoices(models.TextChoices):
        TO_DO = "todo", "To Do"
        IN_PROGRESS = "in_progress", "In Progress"
        DONE = "done", "Done"

    name = models.CharField(max_length=255)
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    description = models.TextField(blank=True, null=True)
    deadline = models.DateField(blank=True, null=True)
    is_completed = models.BooleanField(default=False)
    priority = models.CharField(
        max_length=50,
        choices=PriorityChoices.choices,
        default=PriorityChoices.MEDIUM,
    )
    status = models.CharField(
        max_length=20,
        choices=StatusChoices.choices,
        default=StatusChoices.TO_DO,
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    assignees = models.ManyToManyField(Developer, related_name="tasks")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} [{self.priority}]"

    def save(self, *args, **kwargs):
        if self.pk:
            previous = Task.objects.filter(pk=self.pk).values(
                "is_completed",
                "status",
            ).first()
            if previous:
                status_changed = previous["status"] != self.status
                completed_changed = (
                    previous["is_completed"] != self.is_completed
                )
                if status_changed and not completed_changed:
                    self.is_completed = (
                        self.status == self.StatusChoices.DONE
                    )
                elif completed_changed and not status_changed:
                    if self.is_completed:
                        self.status = self.StatusChoices.DONE
                    elif self.status == self.StatusChoices.DONE:
                        self.status = self.StatusChoices.TO_DO
        else:
            if self.status == self.StatusChoices.DONE and not self.is_completed:
                self.is_completed = True
            elif self.is_completed and self.status != self.StatusChoices.DONE:
                self.status = self.StatusChoices.DONE

        super().save(*args, **kwargs)


class TaskComment(models.Model):
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        Developer,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author} [{self.task}]"
