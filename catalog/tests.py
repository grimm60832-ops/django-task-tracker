from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import Client, TestCase
from django.urls import reverse

from catalog.forms import TaskCommentForm, UserCreateForm
from catalog.models import Position, Project, Task, TaskComment

Developer = get_user_model()


class TaskModelSyncTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.position = Position.objects.create(name="Backend")
        cls.user = Developer.objects.create_user(
            username="dev1",
            password="StrongPassword123!",
            position=cls.position,
        )
        cls.project = Project.objects.create(
            name="Core Project",
            description="Main project",
            author=cls.user,
        )

    def test_create_task_with_done_status_sets_completed(self):
        task = Task.objects.create(
            name="Implement API",
            creator=self.user,
            project=self.project,
            status=Task.StatusChoices.DONE,
            is_completed=False,
        )
        self.assertTrue(task.is_completed)

    def test_create_task_completed_sets_done_status(self):
        task = Task.objects.create(
            name="Write docs",
            creator=self.user,
            project=self.project,
            status=Task.StatusChoices.TO_DO,
            is_completed=True,
        )
        self.assertEqual(task.status, Task.StatusChoices.DONE)

    def test_update_status_to_done_syncs_is_completed(self):
        task = Task.objects.create(
            name="Fix bug",
            creator=self.user,
            project=self.project,
            status=Task.StatusChoices.TO_DO,
            is_completed=False,
        )
        task.status = Task.StatusChoices.DONE
        task.save()
        task.refresh_from_db()
        self.assertTrue(task.is_completed)

    def test_uncheck_completed_resets_done_status(self):
        task = Task.objects.create(
            name="Release v1",
            creator=self.user,
            project=self.project,
            status=Task.StatusChoices.DONE,
            is_completed=True,
        )
        task.is_completed = False
        task.save()
        task.refresh_from_db()
        self.assertEqual(task.status, Task.StatusChoices.TO_DO)


class CatalogFormsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.position = Position.objects.create(name="QA")

    def test_user_create_form_hashes_password(self):
        form = UserCreateForm(
            data={
                "username": "new_dev",
                "email": "new_dev@example.com",
                "position": self.position.pk,
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertNotEqual(user.password, "ComplexPass123!")
        self.assertTrue(user.check_password("ComplexPass123!"))

    def test_task_comment_form_validation(self):
        valid_form = TaskCommentForm(data={"comment": "Looks good"})
        invalid_form = TaskCommentForm(data={"comment": ""})
        self.assertTrue(valid_form.is_valid(), valid_form.errors)
        self.assertFalse(invalid_form.is_valid())


class CatalogViewsAndPermissionsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.position = Position.objects.create(name="Developer")
        cls.staff_user = Developer.objects.create_user(
            username="staff_dev",
            password="StaffPassword123!",
            position=cls.position,
            is_staff=True,
        )
        cls.author = Developer.objects.create_user(
            username="author_dev",
            password="AuthorPassword123!",
            position=cls.position,
        )
        cls.other_user = Developer.objects.create_user(
            username="other_dev",
            password="OtherPassword123!",
            position=cls.position,
        )
        cls.project = Project.objects.create(
            name="Tracker MVP",
            description="MVP scope",
            author=cls.author,
        )
        cls.task = Task.objects.create(
            name="Setup CI",
            creator=cls.author,
            project=cls.project,
        )

    def setUp(self):
        self.client = Client()

    def test_index_view_accessible_anonymously(self):
        response = self.client.get(reverse("catalog:index"))
        self.assertEqual(response.status_code, 200)

    def test_projects_requires_login(self):
        response = self.client.get(reverse("catalog:projects"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_task_create_sets_creator_to_logged_in_user(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("catalog:task-create"),
            data={
                "name": "New Task",
                "description": "Details",
                "priority": Task.PriorityChoices.MEDIUM,
                "status": Task.StatusChoices.TO_DO,
                "project": self.project.pk,
                "assignees": [self.author.pk],
            },
        )
        self.assertEqual(response.status_code, 302)
        created_task = Task.objects.get(name="New Task")
        self.assertEqual(created_task.creator, self.author)

    def test_non_staff_cannot_create_developer(self):
        self.client.force_login(self.other_user)
        response = self.client.get(reverse("catalog:developer-create"))
        self.assertEqual(response.status_code, 403)

    def test_staff_can_open_developer_create_view(self):
        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("catalog:developer-create"))
        self.assertEqual(response.status_code, 200)

    def test_other_user_cannot_change_task_status(self):
        self.client.force_login(self.other_user)
        response = self.client.post(
            reverse("catalog:task-detail", kwargs={"pk": self.task.pk}),
            data={"new_status": Task.StatusChoices.DONE},
        )
        self.assertEqual(response.status_code, 302)
        self.task.refresh_from_db()
        self.assertNotEqual(self.task.status, Task.StatusChoices.DONE)

    def test_author_can_change_task_status(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("catalog:task-detail", kwargs={"pk": self.task.pk}),
            data={"new_status": Task.StatusChoices.DONE},
        )
        self.assertEqual(response.status_code, 302)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.StatusChoices.DONE)
        self.assertTrue(self.task.is_completed)


class BaseCatalogTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.position = Position.objects.create(name="Dev")
        cls.staff = Developer.objects.create_user(
            username="staff", password="Pass12345!",
            position=cls.position, is_staff=True,
        )
        cls.author = Developer.objects.create_user(
            username="author", password="Pass12345!",
            position=cls.position,
        )
        cls.other = Developer.objects.create_user(
            username="other", password="Pass12345!",
            position=cls.position,
        )
        cls.project = Project.objects.create(
            name="Main", description="d", author=cls.author,
        )
        cls.task = Task.objects.create(
            name="Base task", creator=cls.author, project=cls.project,
        )


class AnonymousAccessTest(BaseCatalogTest):
    def test_protected_pages_redirect_to_login(self):
        pk = self.task.pk
        urls = [
            reverse("catalog:projects"),
            reverse("catalog:project-create"),
            reverse("catalog:project-detail", args=[self.project.pk]),
            reverse("catalog:developers"),
            reverse("catalog:developer-create"),
            reverse("catalog:developer-detail", args=[self.author.pk]),
            reverse("catalog:positions"),
            reverse("catalog:tasks"),
            reverse("catalog:task-create"),
            reverse("catalog:task-update", args=[pk]),
            reverse("catalog:task-delete", args=[pk]),
            reverse("catalog:task-detail", args=[pk]),
            reverse("catalog:profile-update"),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login/", response.url)


class DeveloperPermissionsTest(BaseCatalogTest):
    def test_non_staff_cannot_delete_developer(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("catalog:developer-delete", args=[self.author.pk])
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Developer.objects.filter(pk=self.author.pk).exists())

    def test_staff_can_delete_developer(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("catalog:developer-delete", args=[self.other.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Developer.objects.filter(pk=self.other.pk).exists())

    def test_user_cannot_open_update_of_another_developer(self):
        self.client.force_login(self.other)
        response = self.client.get(
            reverse("catalog:developer-update", args=[self.author.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_user_can_open_own_update_page(self):
        self.client.force_login(self.other)
        response = self.client.get(
            reverse("catalog:developer-update", args=[self.other.pk])
        )
        self.assertEqual(response.status_code, 200)

    def test_staff_can_open_update_of_any_developer(self):
        self.client.force_login(self.staff)
        response = self.client.get(
            reverse("catalog:developer-update", args=[self.author.pk])
        )
        self.assertEqual(response.status_code, 200)

    def test_profile_update_edits_current_user(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("catalog:profile-update"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["object"], self.other)


class ProjectPermissionsTest(BaseCatalogTest):
    def test_create_sets_author(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("catalog:project-create"),
            data={"name": "Brand new", "description": "x"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Project.objects.get(name="Brand new").author, self.other
        )

    def test_non_author_cannot_update_project(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("catalog:project-update", args=[self.project.pk]),
            data={"name": "Hacked", "description": "x"},
        )
        self.assertEqual(response.status_code, 403)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Main")

    def test_author_can_update_project(self):
        self.client.force_login(self.author)
        self.client.post(
            reverse("catalog:project-update", args=[self.project.pk]),
            data={"name": "Renamed", "description": "x"},
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Renamed")

    def test_non_author_cannot_delete_project(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("catalog:project-delete", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())

    def test_staff_can_delete_project(self):
        self.client.force_login(self.staff)
        self.client.post(
            reverse("catalog:project-delete", args=[self.project.pk])
        )
        self.assertFalse(Project.objects.filter(pk=self.project.pk).exists())

    def test_non_author_cannot_change_project_status(self):
        new_status = next(
            v for v, _ in Project.StatusChoices.choices
            if v != self.project.status
        )
        self.client.force_login(self.other)
        self.client.post(
            reverse("catalog:project-detail", args=[self.project.pk]),
            data={"new_status": new_status},
        )
        self.project.refresh_from_db()
        self.assertNotEqual(self.project.status, new_status)


class TaskPermissionsAndCommentsTest(BaseCatalogTest):
    def _update_data(self, **extra):
        data = {
            "name": "Base task",
            "description": "d",
            "priority": Task.PriorityChoices.MEDIUM,
            "project": self.project.pk,
            "assignees": [self.author.pk],
        }
        data.update(extra)
        return data

    def test_update_with_completed_sets_done_status(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("catalog:task-update", args=[self.task.pk]),
            data=self._update_data(is_completed="on"),
        )
        self.assertEqual(response.status_code, 302)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.StatusChoices.DONE)
        self.assertTrue(self.task.is_completed)

    def test_non_creator_cannot_update_task(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("catalog:task-update", args=[self.task.pk]),
            data=self._update_data(name="Hacked"),
        )
        self.assertEqual(response.status_code, 403)
        self.task.refresh_from_db()
        self.assertEqual(self.task.name, "Base task")

    def test_non_creator_cannot_delete_task(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("catalog:task-delete", args=[self.task.pk])
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_creator_can_delete_task(self):
        self.client.force_login(self.author)
        self.client.post(reverse("catalog:task-delete", args=[self.task.pk]))
        self.assertFalse(Task.objects.filter(pk=self.task.pk).exists())

    def test_assignee_can_change_task_status(self):
        self.task.assignees.add(self.other)
        self.client.force_login(self.other)
        self.client.post(
            reverse("catalog:task-detail", args=[self.task.pk]),
            data={"new_status": Task.StatusChoices.DONE},
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.StatusChoices.DONE)

    def test_user_can_add_comment(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("catalog:task-detail", args=[self.task.pk]),
            data={"comment": "Nice"},
        )
        self.assertEqual(response.status_code, 302)
        comment = TaskComment.objects.get(task=self.task)
        self.assertEqual(comment.author, self.other)

    def test_user_cannot_delete_foreign_comment(self):
        comment = TaskComment.objects.create(
            task=self.task, author=self.author, comment="Mine",
        )
        self.client.force_login(self.other)
        self.client.post(
            reverse("catalog:task-comment-delete", args=[comment.pk])
        )
        self.assertTrue(TaskComment.objects.filter(pk=comment.pk).exists())

    def test_author_can_delete_own_comment(self):
        comment = TaskComment.objects.create(
            task=self.task, author=self.author, comment="Mine",
        )
        self.client.force_login(self.author)
        self.client.post(
            reverse("catalog:task-comment-delete", args=[comment.pk])
        )
        self.assertFalse(TaskComment.objects.filter(pk=comment.pk).exists())


class SearchAndFilterTest(BaseCatalogTest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        priorities = [v for v, _ in Task.PriorityChoices.choices]
        cls.high, cls.low = priorities[0], priorities[-1]
        Task.objects.create(
            name="Alpha feature", creator=cls.author, project=cls.project,
            status=Task.StatusChoices.DONE, priority=cls.high,
        )
        Task.objects.create(
            name="Beta bugfix", creator=cls.author, project=cls.project,
            status=Task.StatusChoices.TO_DO, priority=cls.low,
        )

    def setUp(self):
        self.client.force_login(self.author)

    def _task_names(self, params):
        response = self.client.get(reverse("catalog:tasks"), params)
        return {task.name for task in response.context["task_list"]}

    def test_search_tasks_by_name_case_insensitive(self):
        names = self._task_names({"name": "ALPHA"})
        self.assertIn("Alpha feature", names)
        self.assertNotIn("Beta bugfix", names)

    def test_filter_tasks_by_status(self):
        names = self._task_names({"status": Task.StatusChoices.DONE})
        self.assertIn("Alpha feature", names)
        self.assertNotIn("Beta bugfix", names)

    def test_filter_tasks_by_priority(self):
        names = self._task_names({"priority": self.low})
        self.assertIn("Beta bugfix", names)
        self.assertNotIn("Alpha feature", names)

    def test_combined_filters(self):
        names = self._task_names(
            {"name": "alpha", "status": Task.StatusChoices.TO_DO}
        )
        self.assertEqual(names, set())

    def test_empty_search_returns_all_tasks(self):
        self.assertEqual(len(self._task_names({})), 3)

    def test_search_form_in_context(self):
        response = self.client.get(reverse("catalog:tasks"))
        self.assertIn("search_form", response.context)

    def test_search_projects_by_q(self):
        Project.objects.create(
            name="Zebra", description="d", author=self.author,
        )
        response = self.client.get(reverse("catalog:projects"), {"q": "zeb"})
        names = {p.name for p in response.context["project_list"]}
        self.assertEqual(names, {"Zebra"})


class LogoutTest(BaseCatalogTest):
    def test_logout_redirects_to_index(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse("catalog:logout"))
        self.assertRedirects(response, reverse("catalog:index"))


class DeleteMessagesTest(BaseCatalogTest):
    def test_task_delete_shows_message(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("catalog:task-delete", args=[self.task.pk]),
            follow=True,
        )
        texts = [str(m) for m in get_messages(response.wsgi_request)]
        self.assertIn("Successfully deleted your task.", texts)
