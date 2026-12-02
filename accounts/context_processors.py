from .models import PagePermission


def sidebar_permissions(request):
    user_perms = set()
    is_super = False

    if request.user.is_authenticated:
        if request.user.is_superuser:
            is_super = True
            # Superuser has all permissions
            user_perms = set(PagePermission.objects.values_list('url_name', flat=True))
        elif getattr(request.user, 'role', None):
            user_perms = set(
                request.user.role.page_permissions.values_list('url_name', flat=True)
            )

    def has(url_name):
        if is_super:
            return True
        return url_name in user_perms

    # ================= Dashboard & Logs =================
    can_view_dashboard = has('dashboard')
    can_view_audit_log = has('audit_log_view')

    # ================= User Management =================
    can_view_users = has('user_view')
    can_create_users = has('user_create')
    can_edit_users = has('user_edit')
    can_delete_users = has('user_delete')

    can_view_roles = has('role_view')
    can_create_roles = has('role_create')
    can_edit_roles = has('role_edit')
    can_delete_roles = has('role_delete')

    can_view_permissions = has('permission_management')
    can_create_permissions = has('permission_create')
    can_edit_permissions = has('permission_edit')
    can_delete_permissions = has('permission_delete')

    can_view_modules = has('module_view')
    can_create_modules = has('module_create')
    can_edit_modules = has('module_edit')
    can_delete_modules = has('module_delete')

    # ================= Customer Management =================
    can_view_customers = has('customer_view')
    can_create_customers = has('customer_create')
    can_edit_customers = has('customer_edit')
    can_delete_customers = has('customer_delete')

    can_view_customer_contacts = has('customer_contact_view')
    can_create_customer_contacts = has('customer_contact_create')
    can_edit_customer_contacts = has('customer_contact_edit')
    can_delete_customer_contacts = has('customer_contact_delete')

    can_view_parent_companies = has('parent_company_view')
    can_create_parent_companies = has('parent_company_create')
    can_edit_parent_companies = has('parent_company_edit')
    can_delete_parent_companies = has('parent_company_delete')

    # ================= Lab Management =================
    can_view_labs = has('lab_view')
    can_create_labs = has('lab_create')
    can_edit_labs = has('lab_edit')
    can_delete_labs = has('lab_delete')

    can_view_designations = has('designation_view')
    can_create_designations = has('designation_create')
    can_edit_designations = has('designation_edit')
    can_delete_designations = has('designation_delete')

    # ================= Test Management =================
    can_view_test_types = has('test_type_view')
    can_create_test_types = has('test_type_create')
    can_edit_test_types = has('test_type_edit')
    can_delete_test_types = has('test_type_delete')

    can_view_sample_types = has('sample_type_view')
    can_create_sample_types = has('sample_type_create')
    can_edit_sample_types = has('sample_type_edit')
    can_delete_sample_types = has('sample_type_delete')

    can_view_tests = has('test_view')
    can_create_tests = has('test_create')
    can_edit_tests = has('test_edit')
    can_delete_tests = has('test_delete')

    can_view_test_parameters = has('test_parameter_view')
    can_create_test_parameters = has('test_parameter_create')
    can_edit_test_parameters = has('test_parameter_edit')
    can_delete_test_parameters = has('test_parameter_delete')

    # ================= Jobs: Quotation =================
    can_view_quotations = has('quotation_view')
    can_create_quotations = has('quotation_create')
    can_edit_quotations = has('quotation_edit')
    can_delete_quotations = has('quotation_delete')

    # ================= Jobs: TRF =================
    can_view_trfs = has('trf_view')
    can_create_trfs = has('trf_create')
    can_edit_trfs = has('trf_edit')
    can_receive_trfs = has('trf_receive') or has('trf_edit')
    can_review_trfs = has('trf_review') or has('trf_edit')
    can_close_trfs = has('trf_close') or has('trf_edit')
    can_revise_trfs = has('trf_revise') or has('trf_edit')
    can_delete_trfs = has('trf_delete')
    can_delete_samples = has('sample_delete') or has('trf_delete') or has('trf_edit')

    # ================= Jobs: Testing Jobs =================
    can_view_testing_jobs = has('testing_job_view')
    can_perform_testing_jobs = has('testing_job_perform')
    can_review_testing_jobs = has('testing_job_review')
    can_revise_testing_jobs = has('testing_job_revise')

    # ================= Jobs: Job Cards =================
    can_view_job_cards = (
        has('job_card_view') or has('job_card_tpcl') or has('job_card_rsl') or has('job_card_ftt') or
        has('job_card_accept') or has('job_card_complete') or
        any(p.startswith('job_card_') for p in user_perms) or
        (request.user.is_authenticated and getattr(request.user, 'lab', None) is not None)
    )
    can_job_card_tpcl = has('job_card_tpcl')
    can_job_card_rsl = has('job_card_rsl')
    can_job_card_ftt = has('job_card_ftt')
    can_accept_job_cards = has('job_card_accept') or has('job_card_edit')
    can_complete_job_cards = has('job_card_complete') or has('job_card_edit')
    can_revise_job_cards = has('job_card_revise') or has('job_card_edit')
    can_retest_job_cards = has('job_card_retest') or has('job_card_edit') or can_complete_job_cards
    can_record_job_card_results = has('job_card_item_results') or has('job_card_edit') or can_complete_job_cards
    can_edit_job_cards = has('job_card_edit') or can_complete_job_cards or can_accept_job_cards or can_retest_job_cards
    can_create_job_cards = has('job_card_create') or can_receive_trfs
    can_delete_job_cards = has('job_card_delete')

    # ================= Jobs: Invoices =================
    can_create_invoices = has('invoice_create')
    can_edit_invoices = has('invoice_edit')
    can_view_invoices = has('invoice_view')
    can_attach_receipt_invoices = has('invoice_receipt')

    # ================= Settings =================
    can_view_settings = has('settings_view')
    can_edit_settings = has('settings_edit')

    # ================= Module Navigation Rollups =================
    can_view_user_management = (
        can_view_users or can_view_roles or can_view_permissions or can_view_modules or can_view_audit_log
    )

    can_view_lab_management = (
        can_view_labs or can_view_designations
    )

    can_view_customer_management = (
        can_view_customers
        or can_view_customer_contacts
        or can_view_parent_companies
    )

    can_view_test_development = (
        can_view_test_types or can_view_sample_types or can_view_tests or can_view_test_parameters
    )

    can_view_jobs = (
        can_view_quotations or can_view_trfs or can_view_job_cards or can_view_testing_jobs or can_view_invoices
    )

    return {
        'user_perms': user_perms,

        'can_view_dashboard': can_view_dashboard,
        'can_view_audit_log': can_view_audit_log,

        'can_view_user_management': can_view_user_management,
        'can_view_users': can_view_users,
        'can_create_users': can_create_users,
        'can_edit_users': can_edit_users,
        'can_delete_users': can_delete_users,

        'can_view_roles': can_view_roles,
        'can_create_roles': can_create_roles,
        'can_edit_roles': can_edit_roles,
        'can_delete_roles': can_delete_roles,

        'can_view_permissions': can_view_permissions,
        'can_create_permissions': can_create_permissions,
        'can_edit_permissions': can_edit_permissions,
        'can_delete_permissions': can_delete_permissions,

        'can_view_modules': can_view_modules,
        'can_create_modules': can_create_modules,
        'can_edit_modules': can_edit_modules,
        'can_delete_modules': can_delete_modules,

        'can_view_lab_management': can_view_lab_management,
        'can_view_labs': can_view_labs,
        'can_create_labs': can_create_labs,
        'can_edit_labs': can_edit_labs,
        'can_delete_labs': can_delete_labs,

        'can_view_designations': can_view_designations,
        'can_create_designations': can_create_designations,
        'can_edit_designations': can_edit_designations,
        'can_delete_designations': can_delete_designations,

        'can_view_customer_management': can_view_customer_management,
        'can_view_customers': can_view_customers,
        'can_create_customers': can_create_customers,
        'can_edit_customers': can_edit_customers,
        'can_delete_customers': can_delete_customers,

        'can_view_customer_contacts': can_view_customer_contacts,
        'can_create_customer_contacts': can_create_customer_contacts,
        'can_edit_customer_contacts': can_edit_customer_contacts,
        'can_delete_customer_contacts': can_delete_customer_contacts,

        'can_view_parent_companies': can_view_parent_companies,
        'can_create_parent_companies': can_create_parent_companies,
        'can_edit_parent_companies': can_edit_parent_companies,
        'can_delete_parent_companies': can_delete_parent_companies,

        'can_view_test_development': can_view_test_development,
        'can_view_test_types': can_view_test_types,
        'can_create_test_types': can_create_test_types,
        'can_edit_test_types': can_edit_test_types,
        'can_delete_test_types': can_delete_test_types,

        'can_view_sample_types': can_view_sample_types,
        'can_create_sample_types': can_create_sample_types,
        'can_edit_sample_types': can_edit_sample_types,
        'can_delete_sample_types': can_delete_sample_types,

        'can_view_tests': can_view_tests,
        'can_create_tests': can_create_tests,
        'can_edit_tests': can_edit_tests,
        'can_delete_tests': can_delete_tests,

        'can_view_test_parameters': can_view_test_parameters,
        'can_create_test_parameters': can_create_test_parameters,
        'can_edit_test_parameters': can_edit_test_parameters,
        'can_delete_test_parameters': can_delete_test_parameters,

        # Jobs
        'can_view_jobs': can_view_jobs,
        'can_view_quotations': can_view_quotations,
        'can_create_quotations': can_create_quotations,
        'can_edit_quotations': can_edit_quotations,
        'can_delete_quotations': can_delete_quotations,

        'can_view_trfs': can_view_trfs,
        'can_create_trfs': can_create_trfs,
        'can_edit_trfs': can_edit_trfs,
        'can_receive_trfs': can_receive_trfs,
        'can_receive_trf': can_receive_trfs,
        'can_review_trfs': can_review_trfs,
        'can_close_trfs': can_close_trfs,
        'can_revise_trfs': can_revise_trfs,
        'can_delete_trfs': can_delete_trfs,
        'can_delete_samples': can_delete_samples,
        'can_delete_sample': can_delete_samples,

        'can_view_testing_jobs': can_view_testing_jobs,
        'can_perform_testing_jobs': can_perform_testing_jobs,
        'can_review_testing_jobs': can_review_testing_jobs,
        'can_revise_testing_jobs': can_revise_testing_jobs,

        'can_view_job_cards': can_view_job_cards,
        'can_job_card_tpcl': can_job_card_tpcl,
        'can_job_card_rsl': can_job_card_rsl,
        'can_job_card_ftt': can_job_card_ftt,
        'can_accept_job_cards': can_accept_job_cards,
        'can_complete_job_cards': can_complete_job_cards,
        'can_revise_job_cards': can_revise_job_cards,
        'can_retest_job_cards': can_retest_job_cards,
        'can_record_job_card_results': can_record_job_card_results,
        'can_edit_job_cards': can_edit_job_cards,
        'can_job_card_tpcl': can_job_card_tpcl,
        'can_job_card_rsl': can_job_card_rsl,
        'can_job_card_ftt': can_job_card_ftt,
        'can_accept_job_cards': can_accept_job_cards,
        'can_complete_job_cards': can_complete_job_cards,
        'can_revise_job_cards': can_revise_job_cards,
        'can_create_job_cards': can_create_job_cards,
        'can_edit_job_cards': can_edit_job_cards,
        'can_delete_job_cards': can_delete_job_cards,

        'can_create_invoices': can_create_invoices,
        'can_edit_invoices': can_edit_invoices,
        'can_view_invoices': can_view_invoices,
        'can_attach_receipt_invoices': can_attach_receipt_invoices,

        'can_view_settings': can_view_settings,
        'can_edit_settings': can_edit_settings,
    }