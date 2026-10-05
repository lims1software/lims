from .models import PagePermission


def sidebar_permissions(request):
    can_view_dashboard = False
    can_view_users = False
    can_view_roles = False
    can_view_permissions = False
    can_view_modules = False
    can_view_audit_log = False

    can_view_lab_management = False
    can_view_labs = False
    can_edit_labs = False
    can_delete_labs = False

    can_view_designations = False
    can_edit_designations = False
    can_delete_designations = False

    can_view_customers = False
    can_view_customer_contacts = False
    can_view_parent_companies = False

    can_view_test_types = False
    can_edit_test_types = False
    can_delete_test_types = False

    can_view_tests = False
    can_create_tests = False
    can_edit_tests = False
    can_delete_tests = False

    if request.user.is_authenticated:

        if request.user.is_superuser:
            can_view_dashboard = True
            can_view_users = True
            can_view_roles = True
            can_view_permissions = True
            can_view_modules = True
            can_view_audit_log = True

            can_view_lab_management = True
            can_view_labs = True
            can_edit_labs = True
            can_delete_labs = True

            can_view_designations = True
            can_edit_designations = True
            can_delete_designations = True

            can_view_customers = True
            can_view_customer_contacts = True
            can_view_parent_companies = True

            can_view_test_types = True
            can_edit_test_types = True
            can_delete_test_types = True

            can_view_tests = True
            can_create_tests = True
            can_edit_tests = True
            can_delete_tests = True

        elif request.user.role:
            role = request.user.role

            def has(url_name):
                return PagePermission.objects.filter(
                    roles=role,
                    url_name=url_name
                ).exists()

            can_view_dashboard = has('dashboard')
            can_view_users = has('user_view')
            can_view_roles = has('role_view')
            can_view_permissions = has('permission_management')
            can_view_modules = has('module_view')
            can_view_audit_log = has('audit_log_view')

            can_view_labs = has('lab_view')
            can_edit_labs = has('lab_edit')
            can_delete_labs = has('lab_delete')

            can_view_designations = has('designation_view')
            can_edit_designations = has('designation_edit')
            can_delete_designations = has('designation_delete')

            can_view_customers = has('customer_view')
            can_view_customer_contacts = has('customer_contact_view')
            can_view_parent_companies = has('parent_company_view')

            can_view_test_types = has('test_type_view')
            can_edit_test_types = has('test_type_edit')
            can_delete_test_types = has('test_type_delete')

            can_view_tests = has('test_view')
            can_create_tests = has('test_create')
            can_edit_tests = has('test_edit')
            can_delete_tests = has('test_delete')

            can_view_lab_management = (
                can_view_labs or can_view_designations
            )

    can_view_customer_management = (
        can_view_customers
        or can_view_customer_contacts
        or can_view_parent_companies
    )

    can_view_test_development = (
        can_view_test_types or can_view_tests
    )

    return {
        'can_view_dashboard': can_view_dashboard,
        'can_view_users': can_view_users,
        'can_view_roles': can_view_roles,
        'can_view_permissions': can_view_permissions,
        'can_view_modules': can_view_modules,
        'can_view_audit_log': can_view_audit_log,

        'can_view_lab_management': can_view_lab_management,
        'can_view_labs': can_view_labs,
        'can_edit_labs': can_edit_labs,
        'can_delete_labs': can_delete_labs,

        'can_view_designations': can_view_designations,
        'can_edit_designations': can_edit_designations,
        'can_delete_designations': can_delete_designations,

        'can_view_customers': can_view_customers,
        'can_view_customer_contacts': can_view_customer_contacts,
        'can_view_customer_management': can_view_customer_management,
        'can_view_parent_companies': can_view_parent_companies,

        'can_view_test_types': can_view_test_types,
        'can_edit_test_types': can_edit_test_types,
        'can_delete_test_types': can_delete_test_types,

        'can_view_tests': can_view_tests,
        'can_create_tests': can_create_tests,
        'can_edit_tests': can_edit_tests,
        'can_delete_tests': can_delete_tests,

        'can_view_test_development': can_view_test_development,
    }