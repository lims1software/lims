from django.db import models
from django.contrib.auth.hashers import make_password, check_password
from auditlog.registry import auditlog
from django.conf import settings

class Lab(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Designation(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

class Customer(models.Model):

    CUSTOMER_TYPE_CHOICES = [
        ('individual', 'Individual'),
        ('company', 'Company'),
    ]

    PAYMENT_MODE_CHOICES = [
        ('cash', 'Cash'),
        ('credit', 'Credit'),
        ('bank', 'Bank'),
        ('online', 'Online'),
    ]

    parent_company = models.ForeignKey(
    'ParentCompany',
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='customers'
)

    customer_type = models.CharField(
        max_length=50,
        choices=CUSTOMER_TYPE_CHOICES
    )

    customer_name = models.CharField(
        max_length=150
    )

    ntn_ftn = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    shipping_address = models.TextField(
        blank=True,
        null=True
    )

    billing_address = models.TextField(
        blank=True,
        null=True
    )

    payment_mode = models.CharField(
        max_length=50,
        choices=PAYMENT_MODE_CHOICES,
        blank=True,
        null=True
    )

    credit_limit = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )

    flat_discount = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )

    attachment = models.FileField(
        upload_to='customer_attachments/',
        blank=True,
        null=True
    )

    login_email = models.EmailField(
        unique=True,
        blank=True,
        null=True
    )

    login_password = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def set_password(self, raw_password):
        self.login_password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(
            raw_password,
            self.login_password
        )

    def __str__(self):
        return self.customer_name

class CustomerContact(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name='contacts'
    )

    contact_person = models.CharField(
        max_length=150
    )

    designation = models.ForeignKey(
        'lab.Designation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='customer_contacts'
    )

    email = models.EmailField(
        blank=True,
        null=True
    )

    phone = models.CharField(
        max_length=30,
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return self.contact_person


class ParentCompany(models.Model):
    name = models.CharField(max_length=150, unique=True)

    def __str__(self):
        return self.name


class TestType(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Test(models.Model):
    test_type = models.ForeignKey(TestType, on_delete=models.PROTECT, related_name='tests')
    test_title = models.CharField(max_length=150)              # pehle "short title"
    description = models.CharField(max_length=500)             # pehle "title"
    numerical_notation = models.CharField(max_length=100, blank=True)
    version = models.CharField(max_length=50, blank=True)
    laboratory = models.ForeignKey(Lab, on_delete=models.PROTECT, related_name='tests')
    operators = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='tests')
    attachment = models.FileField(upload_to='test_methods/', blank=True, null=True)
    iso_accredited = models.BooleanField(default=False)
    details = models.TextField(blank=True)                     # TinyMCE rich text

    # Sample handling
    handling_time = models.PositiveIntegerField(default=0)     # min
    temperature = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    humidity = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)

    # Time management (min)
    test_time = models.PositiveIntegerField(null=True, blank=True)
    man_hours = models.PositiveIntegerField(null=True, blank=True)
    lead_time = models.PositiveIntegerField(null=True, blank=True)

    # Cost (USD)
    manpower_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    equipment_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    consumable_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    environment_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    other_costs = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_costs = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    approved_cost_usd = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    price_usd = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    price_pkr = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.total_costs = (self.manpower_cost + self.equipment_cost + self.consumable_cost
                            + self.environment_cost + self.other_costs)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.test_title


auditlog.register(Lab)
auditlog.register(Designation)
auditlog.register(Customer)
auditlog.register(CustomerContact)
auditlog.register(ParentCompany)

auditlog.register(TestType)
auditlog.register(Test)