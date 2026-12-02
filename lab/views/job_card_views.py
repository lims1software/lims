from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q
from django.contrib import messages
from django.utils import timezone
from accounts.decorators import role_required
from ..models import JobCard, JobCardItem, Lab


def get_user_allowed_labs(user):
    """
    Returns None if user has unrestricted access (superuser or 'job_card_view').
    Returns list of lab tokens/names allowed for user.
    """
    if user.is_superuser:
        return None
    if not getattr(user, 'role', None):
        return []

    role_perms = set(user.role.page_permissions.values_list('url_name', flat=True))
    if 'job_card_view' in role_perms:
        return None

    allowed = []
    if 'job_card_tpcl' in role_perms:
        allowed.append('TPCL')
    if 'job_card_rsl' in role_perms:
        allowed.append('RSL')
    if 'job_card_ftt' in role_perms:
        allowed.append('FTT')

    # Dynamic check for any custom permission like 'job_card_<lab>'
    for perm in role_perms:
        if perm.startswith('job_card_') and perm not in [
            'job_card_view', 'job_card_accept', 'job_card_complete',
            'job_card_revise', 'job_card_create', 'job_card_delete', 'job_card_edit'
        ]:
            code = perm.replace('job_card_', '').strip()
            if code and code not in allowed:
                allowed.append(code)

    # Dynamic fallback: User's assigned laboratory
    if getattr(user, 'lab', None) and user.lab:
        if user.lab.name not in allowed:
            allowed.append(user.lab.name)

    return allowed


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

    items = job_card.items.select_related('sample_test__sample__parent_sample', 'sample_test__test', 'performed_by').order_by('id')

    no_of_samples = job_card.total_samples_count()
    no_of_tests = job_card.total_tests_count()
    completed_tests_count = job_card.items.filter(status='completed').count()

    return render(request, 'lab/jobs/job_card_detail.html', {
        'job_card': job_card,
        'items': items,
        'no_of_samples': no_of_samples,
        'no_of_tests': no_of_tests,
        'completed_tests_count': completed_tests_count,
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
