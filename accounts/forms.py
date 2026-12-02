from django import forms
from .models import CustomUser, Role, PagePermission, PermissionModule
from lab.models import Lab, Designation

INPUT_CLASSES = (
    "w-full px-3.5 py-2.5 "
    "border border-[#E0D4C6] rounded-xl "
    "bg-[#FDFCFB] text-sm text-[#2B2A2E] "
    "placeholder:text-[#7C6A5B]/50 "
    "focus:outline-none focus:ring-2 "
    "focus:ring-[#C7A37E]/30 "
    "focus:border-[#C7A37E] "
    "transition"
)

DATE_INPUT = forms.DateInput(attrs={"class": INPUT_CLASSES, "type": "date"})


class UserProfileFieldsMixin(forms.Form):
    first_name = forms.CharField(
        max_length=50, required=False,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES, "placeholder": "First Name"})
    )
    last_name = forms.CharField(
        max_length=50, required=False,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES, "placeholder": "Last Name"})
    )
    lab = forms.ModelChoiceField(
        queryset=Lab.objects.all(), required=False,
        empty_label="-- Select Lab",
        widget=forms.Select(attrs={"class": INPUT_CLASSES})
    )
    designation = forms.ModelChoiceField(
        queryset=Designation.objects.all(), required=False,
        empty_label="-- Select Designation",
        widget=forms.Select(attrs={"class": INPUT_CLASSES})
    )
    gender = forms.ChoiceField(
        choices=[('', '-- Select Gender')] + CustomUser.GENDER_CHOICES,
        required=False, widget=forms.Select(attrs={"class": INPUT_CLASSES})
    )
    role_assigning_date = forms.DateField(required=False, widget=DATE_INPUT)
    
    cnic = forms.CharField(
        max_length=15, required=False,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES, "placeholder": "35202-1234567-1"})
    )
    phone = forms.CharField(
        max_length=20, required=False,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES, "placeholder": "03001234567"})
    )
    address = forms.CharField(
        max_length=255, required=False,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES, "placeholder": "Address"})
    )
    profile_image = forms.ImageField(
        required=False,
        widget=forms.ClearableFileInput(attrs={"class": INPUT_CLASSES})
    )
    secret_key = forms.CharField(
        max_length=255, required=False,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES, "placeholder": "Secret Key"})
    )
 
    exclude_user_id = None

    def clean_cnic(self):
        cnic = (self.cleaned_data.get("cnic") or "").strip()
        if not cnic:
            return None
        digits = cnic.replace("-", "")
        if not digits.isdigit() or len(digits) != 13:
            raise forms.ValidationError("CNIC must be 13 digits (e.g. 35202-1234567-1).")
        qs = CustomUser.objects.filter(cnic=cnic)
        if self.exclude_user_id:
            qs = qs.exclude(id=self.exclude_user_id)
        if qs.exists():
            raise forms.ValidationError("This CNIC is already registered.")
        return cnic

    def clean_phone(self):
        phone = (self.cleaned_data.get("phone") or "").strip()
        if phone and not phone.replace("+", "").replace("-", "").isdigit():
            raise forms.ValidationError("Enter a valid phone number.")
        return phone or None


class UserCreateForm(UserProfileFieldsMixin, forms.Form):
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "class": INPUT_CLASSES,
                "placeholder": "user@example.com",
                "autocomplete": "email",
            }
        )
    )
   
    password = forms.CharField(
        min_length=8,
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "class": INPUT_CLASSES + " pr-11",
                "placeholder": "••••••••",
                "autocomplete": "new-password",
            }
        )
    )
    role = forms.ModelChoiceField(
        queryset=Role.objects.all(),
        required=False,
        empty_label="Select a role",
        label="Role",
        widget=forms.Select(
            attrs={
                "class": INPUT_CLASSES,
            }
        )
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )
        return email



    def clean_password(self):
        password = self.cleaned_data["password"]
        if len(password) < 8:
            raise forms.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isupper() for char in password):
            raise forms.ValidationError("Password must contain at least one uppercase letter.")
        if not any(char.islower() for char in password):
            raise forms.ValidationError("Password must contain at least one lowercase letter.")
        if not any(char.isdigit() for char in password):
            raise forms.ValidationError("Password must contain at least one number.")
        return password


class UserEditForm(UserProfileFieldsMixin, forms.Form):
   
    role = forms.ModelChoiceField(
        queryset=Role.objects.all(),
        required=False,
        empty_label="Select a role",
        label="Role",
        widget=forms.Select(
            attrs={
                "class": INPUT_CLASSES,
            }
        )
    )
    is_active = forms.BooleanField(
        required=False,
        label="Active",
        widget=forms.CheckboxInput(
            attrs={
                "class": (
                    "h-4 w-4 rounded border-[#E0D4C6] "
                    "text-[#7C6A5B] "
                    "focus:ring-[#C7A37E]"
                )
            }
        )
    )

    def __init__(self, *args, user_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user_id = user_id
        self.exclude_user_id = user_id

   


class PagePermissionForm(forms.ModelForm):
    class Meta:
        model = PagePermission
        fields = ["module", "subgroup", "name", "url_name", "description"]
        widgets = {
            "module": forms.Select(attrs={"class": INPUT_CLASSES}),
            "subgroup": forms.TextInput(attrs={
                "class": INPUT_CLASSES,
                "placeholder": "e.g. Quotation, TRF, Job Cards",
            }),
            "name": forms.TextInput(attrs={
                "class": INPUT_CLASSES,
                "placeholder": "e.g. Create User",
            }),
            "url_name": forms.TextInput(attrs={
                "class": INPUT_CLASSES,
                "placeholder": "e.g. user_create",
            }),
            "description": forms.TextInput(attrs={
                "class": INPUT_CLASSES,
                "placeholder": "What can this permission do?",
            }),
        }


class PermissionModuleForm(forms.ModelForm):
    class Meta:
        model = PermissionModule
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": INPUT_CLASSES,
                "placeholder": "e.g. User Management",
            }),
        }