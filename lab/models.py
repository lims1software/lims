from decimal import Decimal
from django.db import models
from django.utils import timezone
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


class SampleType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class TestingUnit(models.Model):
    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = "Testing Unit"
        verbose_name_plural = "Testing Units"

    def __str__(self):
        return self.name


class TestParameter(models.Model):
    CATEGORY_CHOICES = [
        ('Physical', 'Physical Testing'),
        ('RSL', 'Restricted Substances List (RSL)'),
        ('Comfort', 'Comfort & Weather Protection'),
        ('Other', 'Other Specialized Testing'),
    ]
    OUTPUT_TYPE_CHOICES = [
        ('Numerical', 'Numerical'),
        ('Alphabet / text', 'Alphabet / text'),
        ('Both', 'Both'),
    ]

    parameter_name = models.CharField(max_length=200, unique=True, verbose_name="Parameter Name")
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='Physical')
    test_family = models.CharField(max_length=100, blank=True, verbose_name="Test Family")
    output_type = models.CharField(max_length=50, choices=OUTPUT_TYPE_CHOICES, default='Numerical')
    common_unit = models.CharField(max_length=100, blank=True, verbose_name="Common Unit or Scale")
    alternative_units = models.CharField(max_length=200, blank=True, verbose_name="Alternative Units")
    example_test_method = models.CharField(max_length=250, blank=True, verbose_name="Example Test Method")
    reporting_notes = models.TextField(blank=True, verbose_name="Reporting Notes & Guidance")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category', 'test_family', 'parameter_name']
        verbose_name = "Testing Parameter"
        verbose_name_plural = "Testing Parameter Register"

    def __str__(self):
        unit_str = f" ({self.common_unit})" if self.common_unit else ""
        return f"{self.parameter_name}{unit_str}"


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
    parameters = models.JSONField(default=list, blank=True)    # Dynamic test attributes/parameters [ {name, unit, requirement} ]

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
auditlog.register(SampleType)
auditlog.register(TestingUnit)
auditlog.register(Test)


# ==============================================================================
#                               JOBS MODULE MODELS
# ==============================================================================

class Quotation(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('sent', 'Sent'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('converted', 'Converted to TRF'),
    ]

    quotation_no = models.CharField(max_length=50, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='quotations')
    customer_contact = models.ForeignKey(CustomerContact, on_delete=models.SET_NULL, null=True, blank=True, related_name='quotations')
    quotation_date = models.DateField(auto_now_add=True)
    valid_until = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='draft')

    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    apply_tax = models.BooleanField(default=False)
    tax_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    terms_and_conditions = models.TextField(blank=True)
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_quotations')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def base_amount(self):
        return max(Decimal('0.00'), self.grand_total - self.tax_amount)

    def calculate_totals(self):
        items = list(self.items.filter(status='active'))
        subtotal = sum((Decimal(str(item.total_price)) for item in items), Decimal('0.00'))
        self.subtotal = subtotal
        pct = Decimal(str(self.discount_percentage or '0.00'))
        self.discount_amount = (subtotal * pct) / Decimal('100.00')
        net_amount = max(Decimal('0.00'), self.subtotal - self.discount_amount)

        if self.apply_tax and self.tax_percentage:
            tax_pct = Decimal(str(self.tax_percentage or '0.00'))
            # Tax-Inclusive reverse calculation: Base = Net / (1 + Tax%), Tax = Net - Base
            divider = Decimal('1.00') + (tax_pct / Decimal('100.00'))
            base_amt = net_amount / divider
            self.tax_amount = (net_amount - base_amt).quantize(Decimal('0.01'))
        else:
            self.tax_amount = Decimal('0.00')

        self.grand_total = net_amount
        self.save(update_fields=['subtotal', 'discount_amount', 'apply_tax', 'tax_percentage', 'tax_amount', 'grand_total'])

    def __str__(self):
        return f"{self.quotation_no} - {self.customer.customer_name}"


class QuotationItem(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
    ]

    quotation = models.ForeignKey(Quotation, on_delete=models.CASCADE, related_name='items')
    test = models.ForeignKey(Test, on_delete=models.CASCADE, related_name='quotation_items')
    sample_description = models.CharField(max_length=255, blank=True)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField(default=1)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    cancellation_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        self.total_price = self.unit_price * self.quantity
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.test.test_title} ({self.quotation.quotation_no})"


class QuotationRevision(models.Model):
    quotation = models.ForeignKey(Quotation, on_delete=models.CASCADE, related_name='revisions')
    revision_no = models.PositiveIntegerField(default=1)
    reason = models.TextField(blank=True)
    previous_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    revised_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    previous_grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    revised_grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_adjustment = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='quotation_revisions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-revision_no', '-id']

    def __str__(self):
        return f"{self.quotation.quotation_no} - Rev {self.revision_no}"


class QuotationRevisionItem(models.Model):
    ACTION_CHOICES = [
        ('added', 'Added (+)'),
        ('removed', 'Removed / Cancelled (-)'),
    ]
    revision = models.ForeignKey(QuotationRevision, on_delete=models.CASCADE, related_name='items')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    test = models.ForeignKey(Test, on_delete=models.CASCADE)
    sample_description = models.CharField(max_length=255, blank=True)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField(default=1)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    remarks = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"{self.get_action_display()}: {self.test.test_title} ({self.revision})"


class TRF(models.Model):
    YES_NO_CHOICES = [
        ('yes', 'Yes'),
        ('no', 'No'),
    ]

    STATUS_CHOICES = [
        ('draft', 'TRF Draft'),
        ('trf_generated', 'TRF Generated'),
        ('received', 'Received'),
        ('trf_in_process', 'TRF In Process'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    trf_id = models.CharField(max_length=50, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='trfs')
    customer_contact = models.ForeignKey(CustomerContact, on_delete=models.SET_NULL, null=True, blank=True, related_name='trfs')

    receiving_date = models.DateField()
    delivery_date = models.DateField()

    statement_of_conformity = models.CharField(max_length=10, choices=YES_NO_CHOICES, default='no')
    deviation_from_standard = models.CharField(max_length=10, choices=YES_NO_CHOICES, default='no')
    opinion_required = models.CharField(max_length=10, choices=YES_NO_CHOICES, default='no')
    return_sample = models.CharField(max_length=10, choices=YES_NO_CHOICES, default='no')
    type_of_statement_of_conformity = models.CharField(max_length=100, default='N/A', blank=True)

    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='trf_generated')
    quotation = models.ForeignKey(Quotation, on_delete=models.SET_NULL, null=True, blank=True, related_name='trfs')
    invoice = models.ForeignKey('Invoice', on_delete=models.SET_NULL, null=True, blank=True, related_name='trfs')

    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_trfs')
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='received_trfs')
    received_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_trfs')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='completed_trfs')
    completed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def calculate_grand_total(self):
        total = Decimal('0.00')
        for sample in self.samples.all():
            total += sum(
                (Decimal(str(st.price)) for st in sample.sample_tests.exclude(status='cancelled')),
                Decimal('0.00')
            )
        self.grand_total = total
        self.save(update_fields=['grand_total'])

    def total_samples_count(self):
        return self.samples.count()

    def total_tests_count(self):
        return SampleTest.objects.filter(sample__trf=self).exclude(status='cancelled').count()

    def __str__(self):
        return f"{self.trf_id} - {self.customer.customer_name}"


class Sample(models.Model):
    YES_NO_CHOICES = [
        ('yes', 'Yes'),
        ('no', 'No'),
    ]

    sample_id = models.CharField(max_length=50, unique=True)
    trf = models.ForeignKey(TRF, on_delete=models.CASCADE, related_name='samples')
    parent_sample = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='components')

    sample_description = models.CharField(max_length=255, blank=True)
    sample_type = models.CharField(max_length=100, blank=True)
    sample_color = models.CharField(max_length=100, blank=True)
    sample_reference = models.CharField(max_length=255, blank=True)

    sample_image1 = models.ImageField(upload_to='sample_images/', null=True, blank=True)
    sample_image2 = models.ImageField(upload_to='sample_images/', null=True, blank=True)
    special_requirements = models.TextField(blank=True)

    appropriate_sample_size = models.CharField(max_length=10, choices=YES_NO_CHOICES, default='yes')
    availability_of_resources = models.CharField(max_length=10, choices=YES_NO_CHOICES, default='yes')
    capability = models.CharField(max_length=10, choices=YES_NO_CHOICES, default='yes')

    specifications = models.JSONField(default=dict, blank=True)

    report_date = models.DateField(null=True, blank=True)
    revision_date = models.DateField(null=True, blank=True)
    revision_no = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        if self.sample_description:
            return f"{self.sample_id} ({self.sample_description})"
        return self.sample_id


class SampleTest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ]

    sample = models.ForeignKey(Sample, on_delete=models.CASCADE, related_name='sample_tests')
    test = models.ForeignKey(Test, on_delete=models.CASCADE, related_name='sample_tests')
    quotation_item = models.ForeignKey(QuotationItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='sample_tests')
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending')
    result = models.TextField(blank=True)
    results_data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.price and self.test:
            self.price = self.test.price_pkr or 0
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.sample.sample_id} - {self.test.test_title}"


class JobCard(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
    ]

    job_card_no = models.CharField(max_length=50, unique=True)
    trf = models.ForeignKey(TRF, on_delete=models.CASCADE, related_name='job_cards')
    laboratory = models.ForeignKey(Lab, on_delete=models.PROTECT, related_name='job_cards')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='in_progress')

    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    receiving_at = models.DateTimeField(auto_now_add=True)
    delivery_date = models.DateField(null=True, blank=True)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def total_samples_count(self):
        return self.items.values('sample_test__sample').distinct().count()

    def total_tests_count(self):
        return self.items.exclude(status='cancelled').count()

    def __str__(self):
        return f"{self.job_card_no} - {self.laboratory.name}"


class JobCardItem(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ]

    job_card = models.ForeignKey(JobCard, on_delete=models.CASCADE, related_name='items')
    sample_test = models.ForeignKey(SampleTest, on_delete=models.CASCADE, related_name='job_card_items')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending')
    remarks = models.TextField(blank=True)
    conclusion = models.TextField(blank=True)
    raw_data = models.TextField(blank=True)
    conditions = models.JSONField(default=dict, blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_job_card_items')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='allocated_job_card_items')
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.job_card.job_card_no} - {self.sample_test.test.test_title}"


class Invoice(models.Model):
    STATUS_CHOICES = [
        ('unpaid', 'Unpaid'),
        ('partially_paid', 'Partially Paid'),
        ('paid', 'Paid'),
    ]

    invoice_no = models.CharField(max_length=50, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='invoices')
    invoice_date = models.DateField(default=timezone.now)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    received_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='unpaid')
    remarks = models.CharField(max_length=255, blank=True, default='')

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_invoices')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-id']

    def calculate_totals(self):
        total = sum((t.grand_total for t in self.trfs.all()), Decimal('0.00'))
        self.total_amount = total

        received = sum((r.amount for r in self.receipts.all()), Decimal('0.00'))
        self.received_amount = received

        if self.received_amount >= self.total_amount and self.total_amount > 0:
            self.status = 'paid'
        elif self.received_amount > 0:
            self.status = 'partially_paid'
        else:
            self.status = 'unpaid'

        self.save()

    @property
    def balance_due(self):
        return max(Decimal('0.00'), self.total_amount - self.received_amount)

    @property
    def latest_receipt(self):
        return self.receipts.order_by('-id').first()

    def __str__(self):
        return f"{self.invoice_no} - {self.customer.customer_name}"


class InvoiceReceipt(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='receipts')
    receipt_no = models.CharField(max_length=50, blank=True)
    receipt_file = models.FileField(upload_to='invoice_receipts/')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    remarks = models.CharField(max_length=255, blank=True, default='')

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_receipts')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.invoice.calculate_totals()

    def __str__(self):
        return f"Receipt for {self.invoice.invoice_no} - PKR {self.amount}"


auditlog.register(Lab)
auditlog.register(Designation)
auditlog.register(Customer)
auditlog.register(CustomerContact)
auditlog.register(ParentCompany)
auditlog.register(TestType)
auditlog.register(SampleType)
auditlog.register(TestParameter)
auditlog.register(Test)
auditlog.register(Quotation)
auditlog.register(QuotationItem)
auditlog.register(QuotationRevision)
auditlog.register(QuotationRevisionItem)
auditlog.register(TRF)
auditlog.register(Sample)
auditlog.register(SampleTest)
auditlog.register(JobCard)
auditlog.register(JobCardItem)
auditlog.register(Invoice)
auditlog.register(InvoiceReceipt)