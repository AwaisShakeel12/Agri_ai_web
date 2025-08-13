from django.db import models

# Create your models here.


from django.contrib.auth.models import AbstractUser
# Create your models here.

class User(AbstractUser):
    name = models.CharField(max_length=100)
    email = models.CharField(max_length=100)
    

    REQUIRED_FIELDS = []
    
    
class UserCity(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE) # Assuming Django's default User model
    city = models.CharField(max_length=100)
    # email = models.EmailField(blank=True, null=True) # For future email alerts

    def __str__(self):
        return f"{self.user.username}'s city: {self.city}"    