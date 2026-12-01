from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import LogoutView as AuthLogoutView
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from catalog.forms import (
    DeveloperUpdateForm,
    TaskCommentForm,
    TaskSearchForm,
    UserCreateForm,
)
from catalog.models import (
    Developer,
    Position,
    Project,
    Task,
    TaskComment,
)


class IndexView(TemplateView):
    template_name = "catalog/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["num_developers"] = Developer.objects.count()
        context["num_projects"] = Project.objects.count()
        context["num_tasks"] = Task.objects.count()
        context["num_positions"] = Position.objects.count()
        return context


class ProjectCreateView(LoginRequiredMixin, CreateView):
    model = Project
    fields = ["name", "description"]
    template_name = "catalog/project_form.html"
    success_url = reverse_lazy("catalog:projects")

    def form_valid(self, form):
        messages.success(self.request, "Successfully created a new project.")
        form.instance.author = self.request.user
        return super().form_valid(form)


class ProjectUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Project
    fields = ["name", "description"]
    template_name = "catalog/project_form.html"
    success_url = reverse_lazy("catalog:projects")

    def test_func(self):
        project = self.get_object()
        return (
            self.request.user == project.author
            or self.request.user.is_staff
        )

    def form_valid(self, form):
        messages.success(self.request, "Successfully updated your project.")
        return super().form_valid(form)


class ProjectDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Project
    template_name = "catalog/project_confirm_delete.html"
    success_url = reverse_lazy("catalog:projects")

    def test_func(self):
        project = self.get_object()
        return (
            self.request.user == project.author
            or self.request.user.is_staff
        )

    def form_valid(self, form):
        messages.success(self.request, "Project successfully deleted.")
        return super().form_valid(form)


class ProjectListView(LoginRequiredMixin, ListView):
    model = Project
    template_name = "catalog/project_list.html"
    context_object_name = "project_list"
    paginate_by = 10

    def get_queryset(self):
        queryset_p = super().get_queryset()
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset_p = queryset_p.filter(name__icontains=search_query)

        return queryset_p


class ProjectDetailView(LoginRequiredMixin, DetailView):
    model = Project
    template_name = "catalog/project_detail.html"

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()

        new_status = request.POST.get("new_status")
        if new_status in dict(Project.StatusChoices.choices):
            if (
                request.user != self.object.author
                and not request.user.is_staff
            ):
                messages.error(
                    request,
                    "You do not have permission to change "
                    "this project's status.",
                )
                return redirect("catalog:project-detail", pk=self.object.pk)

            self.object.status = new_status
            self.object.save()
            messages.success(
                self.request,
                "Project status successfully updated."
            )
            return redirect("catalog:project-detail", pk=self.object.pk)

        return redirect("catalog:project-detail", pk=self.object.pk)


class DeveloperListView(LoginRequiredMixin, ListView):
    model = Developer
    template_name = "catalog/developer_list.html"
    paginate_by = 10


class DeveloperCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Developer
    form_class = UserCreateForm
    template_name = "catalog/developer_form.html"
    success_url = reverse_lazy("catalog:developers")

    def test_func(self):
        return (
            self.request.user.is_staff
            or self.request.user.is_superuser
        )

    def form_valid(self, form):
        messages.success(self.request, "Successfully created a new developer.")
        return super().form_valid(form)


class DeveloperDetailView(LoginRequiredMixin, DetailView):
    model = Developer
    template_name = "catalog/developer_detail.html"


class DeveloperUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Developer
    template_name = "catalog/developer_form.html"
    form_class = DeveloperUpdateForm
    success_url = reverse_lazy("catalog:developers")

    def test_func(self):
        developer = self.get_object()
        return self.request.user == developer or self.request.user.is_staff

    def form_valid(self, form):
        messages.success(self.request, "Successfully updated developer.")
        return super().form_valid(form)


class DeveloperDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Developer
    template_name = "catalog/developer_confirm_delete.html"
    success_url = reverse_lazy("catalog:developers")

    def test_func(self):
        return (
            self.request.user.is_staff
            or self.request.user.is_superuser
        )

    def form_valid(self, form):
        messages.success(self.request, "Developer successfully deleted.")
        return super().form_valid(form)


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = Developer
    template_name = "catalog/dev_profile.html"
    form_class = DeveloperUpdateForm
    success_url = reverse_lazy("catalog:developers")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Successfully updated your profile.")
        return super().form_valid(form)


class PositionListView(LoginRequiredMixin, ListView):
    model = Position
    template_name = "catalog/position_list.html"
    paginate_by = 10


class TaskListView(LoginRequiredMixin, ListView):
    model = Task
    template_name = "catalog/task_list.html"
    context_object_name = "task_list"
    paginate_by = 10

    def get_queryset(self):
        queryset = super().get_queryset()
        name = self.request.GET.get("name")
        status = self.request.GET.get("status")
        priority = self.request.GET.get("priority")

        if name:
            queryset = queryset.filter(name__icontains=name)
        if status:
            queryset = queryset.filter(status=status)
        if priority:
            queryset = queryset.filter(priority=priority)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = TaskSearchForm(self.request.GET)
        return context


class TaskCreateView(LoginRequiredMixin, CreateView):
    model = Task
    fields = [
        "name",
        "description",
        "deadline",
        "is_completed",
        "priority",
        "project",
        "assignees",
    ]
    template_name = "catalog/task_form.html"
    success_url = reverse_lazy("catalog:tasks")

    def form_valid(self, form):
        messages.success(self.request, "Successfully created a new task.")
        form.instance.creator = self.request.user
        return super().form_valid(form)


class TaskDetailView(LoginRequiredMixin, DetailView):
    model = Task
    template_name = "catalog/task_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = TaskCommentForm()
        context["status_choices"] = Task.StatusChoices.choices
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()

        new_status = request.POST.get("new_status")
        if new_status in dict(Task.StatusChoices.choices):
            is_allowed = (
                request.user == self.object.creator
                or request.user in self.object.assignees.all()
                or request.user.is_staff
            )

            if not is_allowed:
                messages.error(
                    request,
                    "You do not have permission to change this task's status.",
                )
                return redirect("catalog:task-detail", pk=self.object.pk)

            self.object.status = new_status
            self.object.save()
            messages.success(request, "Task status successfully updated.")
            return redirect("catalog:task-detail", pk=self.object.pk)

        form = TaskCommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.task = self.object
            comment.author = request.user
            comment.save()
            messages.success(request, "Comment added successfully.")
            return redirect("catalog:task-detail", pk=self.object.pk)

        context = self.get_context_data(form=form)
        return self.render_to_response(context)


class TaskUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Task
    fields = [
        "name",
        "description",
        "deadline",
        "is_completed",
        "priority",
        "project",
        "assignees",
    ]
    template_name = "catalog/task_form.html"
    success_url = reverse_lazy("catalog:tasks")

    def test_func(self):
        task = self.get_object()
        return self.request.user == task.creator or self.request.user.is_staff

    def form_valid(self, form):
        messages.success(self.request, "Successfully updated your task.")
        return super().form_valid(form)


class TaskDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Task
    template_name = "catalog/task_confirm_delete.html"
    success_url = reverse_lazy("catalog:tasks")

    def test_func(self):
        task = self.get_object()
        return self.request.user == task.creator or self.request.user.is_staff

    def form_valid(self, form):
        messages.success(self.request, "Successfully deleted your task.")
        return super().form_valid(form)


class TaskCommentDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk, *args, **kwargs):
        comment = get_object_or_404(TaskComment, pk=pk)
        if comment.author != request.user and not request.user.is_staff:
            messages.error(request, "You can only delete your own comments.")
        else:
            comment.delete()
            messages.success(request, "Comment successfully deleted.")
        return redirect("catalog:task-detail", pk=comment.task.pk)


class CustomLogoutView(LoginRequiredMixin, AuthLogoutView):
    next_page = reverse_lazy("catalog:index")

    def dispatch(self, request, *args, **kwargs):
        messages.success(request, "Successfully logged out")
        return super().dispatch(request, *args, **kwargs)
