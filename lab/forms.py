from django import forms
from .models import Lab, Designation, Customer, CustomerContact, ParentCompany, TestType, SampleType, Test
from django.contrib.auth import get_user_model
INPUT_CLASS= (
    "w-full px-3.5 py-2.5 border border-[#E0D4C6] rounded-xl "
    "bg-[#FDFCFB] text-sm text-[#2B2A2E] placeholder:text-[#7C6A5B]/50 "
    "focus:outline-none focus:ring-2 focus:ring-[#C7A37E]/30 "
    "focus:border-[#C7A37E] transition"
    "w-full rounded-xl border border-[#E0D4C6] "
    "bg-[#FDFCFB] px-3 py-2.5 text-sm text-[#2B2A2E] "
    "focus:border-[#C7A37E] focus:outline-none "
    "focus:ring-2 focus:ring-[#C7A37E]/20"
)


class LabForm(forms.ModelForm):
    class Meta:
        model = Lab
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": INPUT_CLASS,
                "placeholder": "Name of Lab",
            }),
        }


class DesignationForm(forms.ModelForm):
    class Meta:
        model = Designation
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": INPUT_CLASS,
                "placeholder": "Name of Designation",
            }),
        }


class ParentCompanyForm(forms.ModelForm):
    class Meta:
        model = ParentCompany
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": INPUT_CLASS,
                "placeholder": "Parent Company Name",
            }),
        }

class CustomerForm(forms.ModelForm):

    class Meta:
        model = Customer

        fields = [
            'parent_company',
            'customer_type',
            'customer_name',
            'ntn_ftn',
            'shipping_address',
            'billing_address',
            'payment_mode',
            'credit_limit',
            'flat_discount',
            'attachment',
            'login_email',
            'login_password',
            'is_active',
        ]

        widgets = {

            'parent_company': forms.Select(
                attrs={
                    'class': INPUT_CLASS
                }
            ),

            'customer_type': forms.Select(
                attrs={
                    'class': INPUT_CLASS
                }
            ),

            'customer_name': forms.TextInput(
                attrs={
                    'placeholder': 'Customer Name',
                    'class': INPUT_CLASS
                }
            ),

            'ntn_ftn': forms.TextInput(
                attrs={
                    'placeholder': '000000000-0',
                    'class': INPUT_CLASS
                }
            ),

            'shipping_address': forms.Textarea(
                attrs={
                    'placeholder': 'Shipping Address',
                    'rows': 3,
                    'class': INPUT_CLASS
                }
            ),

            'billing_address': forms.Textarea(
                attrs={
                    'placeholder': 'Billing Address',
                    'rows': 3,
                    'class': INPUT_CLASS
                }
            ),

            'payment_mode': forms.Select(
                attrs={
                    'class': INPUT_CLASS
                }
            ),

            'credit_limit': forms.NumberInput(
                attrs={
                    'placeholder': 'Credit Limit',
                    'step': '0.01',
                    'class': INPUT_CLASS
                }
            ),

            'flat_discount': forms.NumberInput(
                attrs={
                    'placeholder': 'Flat Discount %',
                    'step': '0.01',
                    'min': '0',
                    'max': '100',
                    'class': INPUT_CLASS
                }
            ),

            'attachment': forms.ClearableFileInput(
                attrs={
                    'class': INPUT_CLASS
                }
            ),

            'login_email': forms.EmailInput(
                attrs={
                    'placeholder': 'Login Email',
                    'class': INPUT_CLASS
                }
            ),

            'login_password': forms.PasswordInput(
                attrs={
                    'placeholder': 'Login Password',
                    'class': INPUT_CLASS
                }
            ),

            'is_active': forms.CheckboxInput(
                attrs={
                    'class': 'h-4 w-4 rounded border-[#E0D4C6] text-[#7C6A5B] focus:ring-[#C7A37E]'
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Existing password edit mein blank rehne do
        if self.instance and self.instance.pk:
            self.fields['login_password'].required = False
            self.fields['login_password'].widget.attrs[
                'placeholder'
            ] = 'Leave blank to keep current password'

    def save(self, commit=True):
        customer = super().save(commit=False)

        password = self.cleaned_data.get('login_password')

        if password:
            customer.set_password(password)

        if commit:
            customer.save()

        return customer


class CustomerContactForm(forms.ModelForm):

    class Meta:
        model = CustomerContact
        fields = ['customer', 'contact_person', 'designation', 'email', 'phone']
        widgets = {
            'customer': forms.Select(attrs={'class': INPUT_CLASS}),
            'contact_person': forms.TextInput(attrs={'placeholder': 'Contact Person', 'class': INPUT_CLASS}),
            'designation': forms.Select(attrs={'class': INPUT_CLASS}),
            'email': forms.EmailInput(attrs={'placeholder': 'Email', 'class': INPUT_CLASS}),
            'phone': forms.TextInput(attrs={'placeholder': 'Phone', 'class': INPUT_CLASS}),
        }

class TestTypeForm(forms.ModelForm):
    class Meta:
        model = TestType
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={"class": INPUT_CLASS, "placeholder": "Name of Test Type"}),
        }


class SampleTypeForm(forms.ModelForm):
    class Meta:
        model = SampleType
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": INPUT_CLASS, "placeholder": "Name of Sample Type (e.g. Fabric, Yarn)"}),
            "description": forms.Textarea(attrs={"class": INPUT_CLASS, "placeholder": "Description / Notes (Optional)", "rows": 3}),
        }


class OperatorChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, user):
        return getattr(user, 'username', None) or str(user)


class TestForm(forms.ModelForm):
    class Meta:
        model = Test
        fields = [
            'test_type', 'test_title', 'description', 'numerical_notation', 'version',
            'laboratory', 'operators', 'attachment', 'iso_accredited', 'details',
            'handling_time', 'temperature', 'humidity',
            'test_time', 'man_hours', 'lead_time',
            'manpower_cost', 'equipment_cost', 'consumable_cost', 'environment_cost',
            'other_costs', 'approved_cost_usd', 'price_usd', 'price_pkr',
        ]
        widgets = {
            'details': forms.Textarea(attrs={'id': 'id_details', 'rows': 10}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['operators'] = OperatorChoiceField(
            queryset=get_user_model().objects.all(),
            required=False,
        )
        for name, field in self.fields.items():
            if name in ('details', 'operators'):
                continue
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'h-4 w-4 rounded border-[#E0D4C6] text-[#7C6A5B] focus:ring-[#C7A37E]'
            else:
                field.widget.attrs['class'] = INPUT_CLASS
        self.fields['test_title'].widget.attrs['placeholder'] = 'Test Title'
        self.fields['description'].widget.attrs['placeholder'] = 'Description'
        for f in ['temperature', 'humidity', 'manpower_cost', 'equipment_cost', 'consumable_cost',
                  'environment_cost', 'other_costs', 'approved_cost_usd', 'price_usd', 'price_pkr']:
            self.fields[f].widget.attrs['step'] = '0.01'
