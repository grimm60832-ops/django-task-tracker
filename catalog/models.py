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
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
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
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._loaded_status = self.__dict__.get("status")
        self._loaded_is_completed = self.__dict__.get("is_completed")

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._loaded_status = instance.__dict__.get("status")
        instance._loaded_is_completed = instance.__dict__.get("is_completed")
        return instance

    def __str__(self):
        return f"{self.name} [{self.priority}]"

    def _sync_completion_and_status(self):
        # Status takes precedence when both status and is_completed change.
        if self._state.adding:
            if self.status == self.StatusChoices.DONE:
                self.is_completed = True
            elif self.is_completed:
                self.status = self.StatusChoices.DONE
            return

        prev_status = (
            self._loaded_status
            if self._loaded_status is not None
            else self.status
        )
        prev_completed = (
            self._loaded_is_completed
            if self._loaded_is_completed is not None
            else self.is_completed
        )

        status_changed = self.status != prev_status
        completed_changed = self.is_completed != prev_completed

        if status_changed:
            self.is_completed = self.status == self.StatusChoices.DONE
        elif completed_changed:
            if self.is_completed:
                self.status = self.StatusChoices.DONE
            elif self.status == self.StatusChoices.DONE:
                self.status = self.StatusChoices.TO_DO

    def save(self, *args, **kwargs):
        self._sync_completion_and_status()
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {
                "status",
                "is_completed",
            }
        super().save(*args, **kwargs)
        self._loaded_status = self.status
        self._loaded_is_completed = self.is_completed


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
