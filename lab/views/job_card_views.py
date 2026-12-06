from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q
from django.contrib import messages
from django.utils import timezone
from accounts.decorators import role_required
from ..models import JobCard, JobCardItem, Lab, Sample

User = get_user_model()


def get_user_allowed_labs(user):
    """
    Returns None if user has unrestricted access (superuser or 'job_card_view'
    without any lab-specific restriction).
    Returns list of lab tokens/names allowed for user when lab-specific
    permissions (e.g. job_card_rsl, job_card_tpcl, job_card_ftt) are assigned.
    """
    if user.is_superuser:
        return None
    if not getattr(user, 'role', None):
        return []

    role_perms = set(user.role.page_permissions.values_list('url_name', flat=True))

    allowed = []
    if 'job_card_tpcl' in role_perms:
        allowed.append('TPCL')
    if 'job_card_rsl' in role_perms:
        allowed.append('RSL')
    if 'job_card_ftt' in role_perms:
        allowed.append('FTT')

    # Dynamic check for any custom permission like 'job_card_<lab>'
    non_lab_perms = {
        'job_card_view', 'job_card_accept', 'job_card_complete',
        'job_card_revise', 'job_card_create', 'job_card_delete',
        'job_card_edit', 'job_card_retest', 'job_card_item_results',
    }
    for perm in role_perms:
        if perm.startswith('job_card_') and perm not in non_lab_perms:
            code = perm.replace('job_card_', '').strip()
            if code and code not in allowed:
                allowed.append(code)

    # Lab-specific permissions always scope the user to those labs,
    # even if they also hold 'job_card_view'.
    if allowed:
        return allowed

    if 'job_card_view' in role_perms:
        return None

    # Dynamic fallback: User's assigned laboratory
    if getattr(user, 'lab', None) and user.lab:
        return [user.lab.name]

    return []


@login_required
@role_required(['job_card_view', 'job_card_tpcl', 'job_card_rsl', 'job_card_ftt', 'job_card_accept', 'job_card_complete'])
def job_card_list(request):
    search_query = request.GET.get('search', '').strip()
    lab_filter = request.GET.get('lab', '').strip()
    status_filter = request.GET.get('status', '').strip()

    job_cards = JobCard.objects.select_related('trf', 'laboratory', 'created_by').prefetch_related('items__sample_test__sample').order_by('-id')
    labs = Lab.objects.all().order_by('name')

    # Granular permission lab-level filtering
    allowed_labs = get_user_allowed_labs(request.user)
    if allowed_labs is not None:
        if allowed_labs:
            q_labs = Q()
            q_lab_obj = Q()
            for l_name in allowed_labs:
                q_labs |= Q(laboratory__name__icontains=l_name)
                q_lab_obj |= Q(name__icontains=l_name)
            job_cards = job_cards.filter(q_labs)
            labs = labs.filter(q_lab_obj)
        else:
            job_cards = job_cards.none()
            labs = labs.none()

    if search_query:
        job_cards = job_cards.filter(
            Q(job_card_no__icontains=search_query) |
            Q(trf__trf_id__icontains=search_query) |
            Q(trf__customer__customer_name__icontains=search_query) |
            Q(laboratory__name__icontains=search_query)
        )

    if lab_filter:
        job_cards = job_cards.filter(laboratory_id=lab_filter)

    if status_filter:
        job_cards = job_cards.filter(status=status_filter)

    paginator = Paginator(job_cards, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'lab/jobs/job_card_list.html', {
        'page_obj': page_obj,
        'labs': labs,
        'search_query': search_query,
        'lab_filter': lab_filter,
        'status_filter': status_filter,
    })


def _sync_job_card_and_trf_status(job_card, user, reopen_if_rejected=True, allow_revert=True):
    """Synchronize JobCard status from its active items and update parent TRF completion."""
    active_items = job_card.items.exclude(status='cancelled')
    all_items_done = active_items.exists() and active_items.filter(status='completed').count() == active_items.count()

    if job_card.status == 'rejected':
        if reopen_if_rejected:
            job_card.status = 'completed' if all_items_done else 'in_progress'
            job_card.save(update_fields=['status', 'updated_at'])
    elif all_items_done:
        if job_card.status != 'completed':
            job_card.status = 'completed'
            job_card.save(update_fields=['status', 'updated_at'])
    elif allow_revert and job_card.status == 'completed':
        job_card.status = 'in_progress'
        job_card.save(update_fields=['status', 'updated_at'])

    trf = job_card.trf
    update_fields = []

    if job_card.status in ('completed', 'rejected') and user and not trf.reviewed_by:
        trf.reviewed_by = user
        trf.reviewed_at = timezone.now()
        update_fields.extend(['reviewed_by', 'reviewed_at'])

    all_trf_cards = trf.job_cards.all()
    if all_trf_cards.exists() and all_trf_cards.filter(status='completed').count() == all_trf_cards.count():
        if user and not trf.received_by:
            trf.received_by = user
            trf.received_at = timezone.now()
            update_fields.extend(['received_by', 'received_at'])
        if user and not trf.reviewed_by:
            trf.reviewed_by = user
            trf.reviewed_at = timezone.now()
            update_fields.extend(['reviewed_by', 'reviewed_at'])
        if trf.status != 'completed' or not trf.completed_by:
            trf.status = 'completed'
            trf.completed_by = user
            trf.completed_at = timezone.now()
            update_fields.extend(['status', 'completed_by', 'completed_at'])
    elif trf.status == 'completed':
        trf.status = 'trf_in_process'
        trf.completed_by = None
        trf.completed_at = None
        update_fields.extend(['status', 'completed_by', 'completed_at'])

    if update_fields:
        update_fields.append('updated_at')
        trf.save(update_fields=list(dict.fromkeys(update_fields)))


@login_required
@role_required(['job_card_view', 'job_card_tpcl', 'job_card_rsl', 'job_card_ftt', 'job_card_accept', 'job_card_complete'])
def job_card_detail(request, pk):
    job_card = get_object_or_404(
        JobCard.objects.select_related('trf__customer', 'laboratory', 'created_by'),
        pk=pk
    )

    # Granular permission lab-level check for non-superusers
    allowed_labs = get_user_allowed_labs(request.user)
    if allowed_labs is not None:
        if not any(l_name.lower() in job_card.laboratory.name.lower() for l_name in allowed_labs):
            messages.error(request, 'You do not have permission to view Job Cards from this laboratory.')
            return redirect('job_card_list')

    items = list(
        job_card.items.select_related(
            'sample_test__sample__parent_sample',
            'sample_test__test__test_type',
            'performed_by', 'assigned_by', 'assigned_to',
        ).prefetch_related('sample_test__sample__components').order_by('id')
    )

    distinct_samples = []
    seen_sample_ids = set()
    for it in items:
        s = it.sample_test.sample
        if s.id not in seen_sample_ids:
            seen_sample_ids.add(s.id)
            distinct_samples.append(s)

    no_of_samples = job_card.total_samples_count()
    no_of_tests = job_card.total_tests_count()
    completed_tests_count = job_card.items.filter(status='completed').count()

    return render(request, 'lab/jobs/job_card_detail.html', {
        'job_card': job_card,
        'items': items,
        'distinct_samples': distinct_samples,
        'no_of_samples': no_of_samples,
        'no_of_tests': no_of_tests,
        'completed_tests_count': completed_tests_count,
    })


@login_required
@role_required(['job_card_edit', 'job_card_complete'])
def job_card_sample_update(request, pk, sample_id):
    job_card = get_object_or_404(JobCard, pk=pk)
    sample = get_object_or_404(Sample, pk=sample_id, trf=job_card.trf)
    if request.method == 'POST':
        report_date = request.POST.get('report_date') or None
        revision_date = request.POST.get('revision_date') or None
        rev_no_raw = request.POST.get('revision_no', '0')
        try:
            rev_no = max(0, int(rev_no_raw))
        except (ValueError, TypeError):
            rev_no = sample.revision_no or 0

        sample.report_date = report_date
        sample.revision_date = revision_date
        sample.revision_no = rev_no
        sample.save(update_fields=['report_date', 'revision_date', 'revision_no', 'updated_at'])
        messages.success(request, f'Report metadata updated for {sample.sample_id}.')
    return redirect('job_card_detail', pk=job_card.id)


@login_required
@role_required(['job_card_view', 'job_card_tpcl', 'job_card_rsl', 'job_card_ftt', 'job_card_accept', 'job_card_complete'])
def job_card_sample_report(request, pk, sample_id):
    job_card = get_object_or_404(
        JobCard.objects.select_related('trf__customer', 'laboratory'),
        pk=pk
    )
    allowed_labs = get_user_allowed_labs(request.user)
    if allowed_labs is not None:
        if not any(l_name.lower() in job_card.laboratory.name.lower() for l_name in allowed_labs):
            messages.error(request, 'You do not have permission to view reports from this laboratory.')
            return redirect('job_card_list')

    sample = get_object_or_404(Sample, pk=sample_id, trf=job_card.trf)
    sample_items = job_card.items.filter(sample_test__sample=sample).select_related(
        'sample_test__test', 'performed_by'
    ).order_by('id')

    return render(request, 'lab/jobs/job_card_sample_report.html', {
        'job_card': job_card,
        'sample': sample,
        'sample_items': sample_items,
    })


@login_required
@role_required(['job_card_view', 'job_card_tpcl', 'job_card_rsl', 'job_card_ftt', 'job_card_accept', 'job_card_complete', 'job_card_item_results'])
def job_card_item_detail(request, pk):
    item = get_object_or_404(
        JobCardItem.objects.select_related(
            'job_card__trf__customer',
            'job_card__laboratory',
            'sample_test__sample__parent_sample',
            'sample_test__test__test_type',
            'assigned_by', 'assigned_to', 'performed_by',
        ),
        pk=pk
    )
    job_card = item.job_card
    allowed_labs = get_user_allowed_labs(request.user)
    if allowed_labs is not None:
        if not any(l_name.lower() in job_card.laboratory.name.lower() for l_name in allowed_labs):
            messages.error(request, 'You do not have permission to view this Sample Test.')
            return redirect('job_card_list')

    if request.method == 'POST':
        user_perms = set()
        if not request.user.is_superuser and getattr(request.user, 'role', None):
            user_perms = set(request.user.role.page_permissions.values_list('url_name', flat=True))
        can_edit_item = request.user.is_superuser or bool(user_perms.intersection({
            'job_card_edit', 'job_card_complete', 'job_card_accept', 'job_card_retest', 'job_card_item_results', 'job_card_revise'
        }))
        if not can_edit_item:
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied

        action = request.POST.get('action', 'save')
        if item.status == 'cancelled':
            messages.error(request, 'Cancelled test cannot be modified.')
            return redirect('job_card_item_detail', pk=item.id)

        if action == 'revise':
            item.status = 'rejected'
            item.remarks = request.POST.get('remarks', item.remarks).strip()
            item.save()
            st = item.sample_test
            st.status = 'rejected'
            st.save(update_fields=['status'])
            _sync_job_card_and_trf_status(job_card, request.user, reopen_if_rejected=False)
            messages.warning(request, 'Sample Test sent for Revision / Retest.')
            return redirect('job_card_item_detail', pk=item.id)

        # Save results / assignment / conditions / conclusion / raw_data
        assigned_to_id = request.POST.get('assigned_to') or None
        if assigned_to_id:
            if str(item.assigned_to_id or '') != str(assigned_to_id):
                item.assigned_to_id = assigned_to_id
                item.assigned_by = request.user
        elif not item.assigned_to:
            item.assigned_to = request.user
            item.assigned_by = item.assigned_by or request.user

        new_status = request.POST.get('status', item.status).strip()
        if new_status in dict(JobCardItem.STATUS_CHOICES):
            item.status = new_status

        if item.status in ('in_progress', 'completed') and not item.started_at:
            item.started_at = timezone.now()
        if item.status == 'completed':
            item.completed_at = timezone.now()
            item.performed_by = request.user

        # Parameters
        param_names = request.POST.getlist('param_name[]')
        param_values = request.POST.getlist('param_value[]')
        param_units = request.POST.getlist('param_unit[]')
        results_data = dict(item.sample_test.results_data or {})
        if param_names:
            results_data = {}
            for name, val, unit in zip(param_names, param_values, param_units):
                n, v, u = name.strip(), val.strip(), unit.strip()
                if n:
                    results_data[n] = f"{v} {u}".strip() if (u and v) else v

        temp = request.POST.get('condition_temperature', '').strip()
        hum = request.POST.get('condition_humidity', '').strip()
        conditions = {}
        if temp:
            conditions['Temperature °C'] = temp
        if hum:
            conditions['Humidity %'] = hum
        if conditions or ('condition_temperature' in request.POST or 'condition_humidity' in request.POST):
            item.conditions = conditions

        item.conclusion = request.POST.get('conclusion', item.conclusion).strip()
        item.raw_data = request.POST.get('raw_data', item.raw_data).strip()
        item.remarks = request.POST.get('remarks', item.remarks).strip()
        item.save()

        st = item.sample_test
        st.status = item.status
        st.results_data = results_data
        st.result = item.remarks or item.conclusion
        st.save()

        _sync_job_card_and_trf_status(job_card, request.user, reopen_if_rejected=True)
        messages.success(request, 'Sample Test details saved.')
        return redirect('job_card_item_detail', pk=item.id)

    staff_users = User.objects.filter(is_active=True).order_by('first_name', 'last_name', 'email')
    conds = item.conditions or {}
    return render(request, 'lab/jobs/job_card_item_detail.html', {
        'item': item,
        'job_card': job_card,
        'sample': item.sample_test.sample,
        'test': item.sample_test.test,
        'trf': job_card.trf,
        'staff_users': staff_users,
        'cond_temp': conds.get('Temperature °C', ''),
        'cond_hum': conds.get('Humidity %', ''),
    })


@login_required
@role_required(['job_card_complete', 'job_card_accept', 'job_card_edit'])
def job_card_item_update_status(request, pk):
    item = get_object_or_404(JobCardItem.objects.select_related('job_card__trf', 'sample_test'), pk=pk)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        remarks = request.POST.get('remarks', '')

        if item.status == 'cancelled':
            return JsonResponse({'success': False, 'message': 'This test has been cancelled by customer request and cannot be modified.'}, status=400)

        if new_status in dict(JobCardItem.STATUS_CHOICES):
            item.status = new_status
            if remarks:
                item.remarks = remarks
            if new_status == 'completed':
                item.completed_at = timezone.now()
                item.performed_by = request.user
            item.save()

            # Synchronize with SampleTest
            st = item.sample_test
            st.status = new_status
            if remarks:
                st.result = remarks
            st.save()

            job_card = item.job_card
            _sync_job_card_and_trf_status(job_card, request.user, reopen_if_rejected=True)

            return JsonResponse({'success': True, 'message': 'Test status updated.', 'job_card_status': job_card.status})

    return JsonResponse({'success': False, 'message': 'Invalid request.'}, status=400)


@login_required
@role_required(['job_card_view', 'job_card_complete', 'job_card_accept', 'job_card_edit'])
def job_card_item_get_data(request, pk):
    item = get_object_or_404(JobCardItem.objects.select_related('sample_test__sample', 'sample_test__test'), pk=pk)
    test = item.sample_test.test
    sample = item.sample_test.sample

    return JsonResponse({
        'item_id': item.id,
        'sample_id': sample.sample_id,
        'sample_description': sample.sample_description,
        'test_title': test.test_title,
        'numerical_notation': test.numerical_notation,
        'status': item.status,
        'remarks': item.remarks,
        'parameters': test.parameters or [],
        'results_data': item.sample_test.results_data or {},
    })


@login_required
@role_required(['job_card_complete', 'job_card_accept', 'job_card_edit', 'job_card_retest', 'job_card_item_results'])
def job_card_item_save_results(request, pk):
    item = get_object_or_404(JobCardItem.objects.select_related('job_card__trf', 'sample_test__test'), pk=pk)
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method.'}, status=405)

    if item.status == 'cancelled':
        return JsonResponse({'success': False, 'message': 'This test has been cancelled and cannot be modified.'}, status=400)

    new_status = request.POST.get('status', item.status).strip()
    remarks = request.POST.get('remarks', '').strip()

    # Dynamic attribute values from POST
    param_names = request.POST.getlist('param_name[]')
    param_values = request.POST.getlist('param_value[]')
    param_units = request.POST.getlist('param_unit[]')

    results_data = {}
    summary_parts = []
    for name, val, unit in zip(param_names, param_values, param_units):
        n = name.strip()
        v = val.strip()
        u = unit.strip()
        if n:
            display_val = f"{v} {u}".strip() if (u and v) else v
            results_data[n] = display_val
            if v:
                summary_parts.append(f"{n}: {display_val}")

    # Build comprehensive result string
    result_text = ", ".join(summary_parts)
    if remarks:
        result_text = f"{result_text} ({remarks})" if result_text else remarks

    # Update item
    if new_status in dict(JobCardItem.STATUS_CHOICES):
        item.status = new_status
    item.remarks = result_text
    if item.status == 'completed':
        item.completed_at = timezone.now()
        item.performed_by = request.user
    item.save()

    # Synchronize SampleTest
    st = item.sample_test
    st.status = item.status
    st.results_data = results_data
    st.result = result_text
    st.save()

    # Check overall Job Card & TRF status (including revise/retest scenario)
    job_card = item.job_card
    _sync_job_card_and_trf_status(job_card, request.user, reopen_if_rejected=True)

    return JsonResponse({
        'success': True,
        'message': 'Test results and status successfully saved.',
        'item_status': item.status,
        'item_remarks': item.remarks,
        'job_card_status': job_card.status,
    })


@login_required
@role_required(['job_card_revise', 'job_card_edit'])
def job_card_revise(request, pk):
    job_card = get_object_or_404(JobCard, pk=pk)
    if request.method == 'POST':
        reason = request.POST.get('reason', '')
        job_card.status = 'rejected'
        job_card.rejected_at = timezone.now()
        job_card.rejection_reason = reason
        job_card.save()
        _sync_job_card_and_trf_status(job_card, request.user, reopen_if_rejected=False)
        messages.warning(request, f'Job Card {job_card.job_card_no} marked as Rejected/Revise.')
    return redirect('job_card_detail', pk=job_card.id)


@login_required
@role_required(['job_card_edit', 'job_card_accept', 'job_card_retest'])
def job_card_reopen(request, pk):
    job_card = get_object_or_404(JobCard, pk=pk)
    if request.method == 'POST':
        job_card.status = 'in_progress'
        job_card.save(update_fields=['status', 'updated_at'])
        _sync_job_card_and_trf_status(job_card, request.user, reopen_if_rejected=False)
        messages.success(request, f'Job Card {job_card.job_card_no} reopened for testing.')
    return redirect('job_card_detail', pk=job_card.id)


@login_required
@role_required(['job_card_complete', 'job_card_edit'])
def job_card_complete(request, pk):
    job_card = get_object_or_404(JobCard, pk=pk)
    if request.method == 'POST':
        # Mark all active pending/in_progress items as completed
        for item in job_card.items.exclude(status='cancelled'):
            if item.status != 'completed':
                item.status = 'completed'
                item.completed_at = timezone.now()
                item.performed_by = request.user
                item.save()
                st = item.sample_test
                st.status = 'completed'
                st.save()

        job_card.status = 'completed'
        job_card.save(update_fields=['status', 'updated_at'])

        _sync_job_card_and_trf_status(job_card, request.user, reopen_if_rejected=False, allow_revert=False)

        messages.success(request, f'Job Card {job_card.job_card_no} marked as Completed.')
    return redirect('job_card_detail', pk=job_card.id)
