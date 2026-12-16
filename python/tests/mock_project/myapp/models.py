from django.db import models


class Author(models.Model):
    name = models.CharField(max_length=50, help_text="The author's pen name")

    class Meta:
        app_label = "myapp"


class MyModel(models.Model):
    name = models.CharField(max_length=100, help_text="The name of the item")
    description = models.TextField(blank=True, verbose_name="Item description")
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    author = models.ForeignKey(Author, null=True, on_delete=models.SET_NULL)

    class Meta:
        app_label = "myapp"
