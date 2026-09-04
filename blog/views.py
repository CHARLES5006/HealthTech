from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib.auth.models import User
from django.db.models import Q
from django.utils.text import slugify
from accounts.notifications import notify_on_commit
from .models import Post, Comment, Category, Subscriber
from .forms import PostForm, CommentForm


def ensure_default_categories():
    default_categories = [
        "General Health",
        "Cardiology",
        "Pediatrics",
        "Mental Health",
        "Nutrition & Wellness",
        "Pharmacology"
    ]
    if not Category.objects.exists():
        for cat_name in default_categories:
            Category.objects.create(name=cat_name, slug=slugify(cat_name))


@login_required
def subscribe(request):
    if request.method == 'POST':
        email = (request.POST.get('email') or request.user.email).strip().lower()
        try:
            validate_email(email)
            subscriber, created = Subscriber.objects.get_or_create(email=email)
            if not subscriber.is_active:
                subscriber.is_active = True
                subscriber.save(update_fields=['is_active'])
            messages.success(request, 'You are subscribed to HealthTech articles.')
        except (ValidationError, ValueError):
            messages.error(request, 'Please provide a valid email address.')
    return redirect('blog:post_list')


class PostListView(ListView):
    model = Post
    template_name = 'blog/post_list.html'
    context_object_name = 'posts'
    paginate_by = 6

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get('q')
        category_slug = self.request.GET.get('category')

        if query:
            queryset = queryset.filter(
                Q(title__icontains=query) |
                Q(content__icontains=query) |
                Q(category__name__icontains=query)
            )
        
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)

        return queryset.distinct().order_by('-created_at')

    def get_context_data(self, **kwargs):
        ensure_default_categories()
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.all()
        context['search_query'] = self.request.GET.get('q', '')
        context['selected_category'] = self.request.GET.get('category', '')
        return context


class PostDetailView(DetailView):
    model = Post
    template_name = 'blog/post_detail.html'
    context_object_name = 'post'

    def get_context_data(self, **kwargs):
        ensure_default_categories()
        context = super().get_context_data(**kwargs)
        context['comment_form'] = CommentForm()
        context['categories'] = Category.objects.all()
        return context

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, "Please log in to leave a comment.")
            return redirect('login')

        self.object = self.get_object()
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = self.object
            comment.author = request.user
            comment.save()
            messages.success(request, "Your comment has been posted.")
            return redirect('blog:post_detail', pk=self.object.pk)
        
        context = self.get_context_data()
        context['comment_form'] = form
        return self.render_to_response(context)


class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    template_name = 'blog/post_form.html'

    def get_context_data(self, **kwargs):
        ensure_default_categories()
        return super().get_context_data(**kwargs)

    def form_valid(self, form):
        form.instance.author = self.request.user
        response = super().form_valid(form)
        recipients = Subscriber.objects.filter(is_active=True).values_list('email', flat=True)
        notify_on_commit(
            f"New HealthTech article: {self.object.title}",
            f"A new article, '{self.object.title}', has been published on HealthTech.",
            recipients,
        )
        messages.success(self.request, "Article published successfully!")
        return response


class PostUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Post
    form_class = PostForm
    template_name = 'blog/post_form.html'

    def form_valid(self, form):
        messages.success(self.request, "Article updated successfully!")
        return super().form_valid(form)

    def test_func(self):
        post = self.get_object()
        return self.request.user == post.author or self.request.user.is_staff


class PostDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Post
    template_name = 'blog/post_confirm_delete.html'
    success_url = reverse_lazy('blog:post_list')

    def test_func(self):
        post = self.get_object()
        return self.request.user == post.author or self.request.user.is_staff


@login_required
def update_post_category(request, pk):
    """Allows post authors and staff to update an article's category directly."""
    post = get_object_or_404(Post, pk=pk)
    if request.user == post.author or request.user.is_staff:
        if request.method == 'POST':
            category_id = request.POST.get('category_id')
            if category_id:
                category = get_object_or_404(Category, id=category_id)
                post.category = category
                messages.success(request, f"Article categorised under '{category.name}'.")
            else:
                post.category = None
                messages.info(request, "Category removed from article.")
            post.save()
    else:
        messages.error(request, "You do not have permission to modify this article.")
    return redirect('blog:post_detail', pk=pk)


@login_required
@require_POST
def like_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if post.likes.filter(id=request.user.id).exists():
        post.likes.remove(request.user)
    else:
        post.likes.add(request.user)
    return redirect('blog:post_detail', pk=pk)


@login_required
@require_POST
def delete_comment(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if request.user == comment.author or request.user == comment.post.author or request.user.is_staff:
        post_pk = comment.post.pk
        comment.delete()
        messages.success(request, "Comment deleted successfully.")
        return redirect('blog:post_detail', pk=post_pk)
    else:
        messages.error(request, "You do not have permission to delete this comment.")
        return redirect('blog:post_detail', pk=comment.post.pk)