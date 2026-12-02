from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from auditlog.registry import auditlog


# =============================== Permission Module =========================
class PermissionModule(models.Model):
    name = models.CharField(max_length=100, unique=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


# =============================== Role Model =========================
class Role(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return self.name


# =============================== Page Permission Model =========================
class PagePermission(models.Model):
    module = models.ForeignKey(
        PermissionModule,
        on_delete=models.CASCADE,
        related_name='permissions',
        null=True,
        blank=True
    )
    name = models.CharField(max_length=100, unique=True)
    subgroup = models.CharField(max_length=100, blank=True, default='')
    url_name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True, null=True)
    roles = models.ManyToManyField(
        Role,
        related_name='page_permissions',
        blank=True
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.name


# =============================== Custom User Manager =========================
class CustomUserManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Email is required')

        email = self.normalize_email(email)

        user = self.model(
            email=email,
            **extra_fields
        )

        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True')

        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True')

        return self.create_user(
            email,
            password,
            **extra_fields
        )


# =============================== Custom User Model =========================
class CustomUser(AbstractBaseUser, PermissionsMixin):

    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ]

    email = models.EmailField(unique=True)

    first_name = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    last_name = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users'
    )

    lab = models.ForeignKey(
        'lab.Lab',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users'
    )

    designation = models.ForeignKey(
        'lab.Designation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users'
    )

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        blank=True,
        null=True
    )

    role_assigning_date = models.DateField(
        blank=True,
        null=True
    )

  

    cnic = models.CharField(
        max_length=15,
        unique=True,
        blank=True,
        null=True
    )

    phone = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    address = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    profile_image = models.ImageField(
        upload_to='profile_images/',
        blank=True,
        null=True
    )

    secret_key = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    objects = CustomUserManager()
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email

    @property
    def username(self):
        return self.email

    @property
    def full_name(self):
        name = f"{self.first_name or ''} {self.last_name or ''}".strip()
        return name if name else self.email

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.first_name if self.first_name else self.email


# =============================== Audit Log =========================
auditlog.register(
    Role,
    m2m_fields={'page_permissions'}
)

auditlog.register(PagePermission)

auditlog.register(PermissionModule)

auditlog.register(
    CustomUser,
    exclude_fields=['secret_key']
)