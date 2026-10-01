from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, Role, PagePermission


class CustomUserAdmin(UserAdmin):

    model = CustomUser

    list_display = (
        'email',
        'first_name',
        'last_name',
        'role',
        'is_staff',
        'is_active',
    )

    ordering = ('email',)

    fieldsets = (
        (
            None,
            {
                'fields': (
                    'email',
                    'password',
                    'first_name',
                    'last_name',
                    'role',
                    'lab',
                    'designation',
                    'gender',
                    'role_assigning_date',
                    'date_of_birth',
                    'cnic',
                    'phone',
                    'address',
                    'profile_image',
                )
            },
        ),
        (
            'Permissions',
            {
                'fields': (
                    'is_active',
                    'is_staff',
                    'is_superuser',
                    'groups',
                    'user_permissions',
                )
            },
        ),
    )

    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': (
                    'email',
                    'password1',
                    'password2',
                    'first_name',
                    'last_name',
                    'role',
                    'lab',
                    'designation',
                    'is_staff',
                    'is_active',
                ),
            },
        ),
    )

    search_fields = (
        'email',
        'first_name',
        'last_name',
    )


admin.site.register(CustomUser, CustomUserAdmin)

admin.site.register(Role)

admin.site.register(PagePermission)