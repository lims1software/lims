import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q
from django.contrib import messages
from django.utils import timezone
from accounts.decorators import role_required
from ..models import Customer, CustomerContact, Test, TRF, Sample, SampleTest, JobCard, SampleType
from ..utils import generate_trf_id, generate_sample_id, generate_job_cards_for_trf

User = get_user_model()


@login_required
@role_required('trf_view')
def trf_list(request):
    search_query = request.GET.get('search', '').strip()
    status_filter = request.GET.get('status', '').strip()

    trfs = TRF.objects.select_related('customer', 'customer_contact').prefetch_related('job_cards__laboratory', 'samples').order_by('-id')

    if search_query:
        trfs = trfs.filter(
            Q(trf_id__icontains=search_query) |
            Q(customer__customer_name__icontains=search_query) |
            Q(customer_contact__contact_person__icontains=search_query) |
            Q(job_cards__job_card_no__icontains=search_query)
        ).distinct()

    if status_filter:
        trfs = trfs.filter(status=status_filter)

    paginator = Paginator(trfs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    customers = Customer.objects.filter(is_active=True).order_by('customer_name')

    return render(request, 'lab/jobs/trf_list.html', {
        'page_obj': page_obj,
        'customers': customers,
        'search_query': search_query,
        'status_filter': status_filter,
    })


@login_required
@role_required('trf_create')
def trf_create(request):
    if request.method != 'POST':
        return redirect('trf_list')

    customer_id = request.POST.get('customer')
    contact_id = request.POST.get('customer_contact') or None
    receiving_date = request.POST.get('receiving_date')
    delivery_date = request.POST.get('delivery_date')
    statement_of_conformity = request.POST.get('statement_of_conformity', 'no')
    deviation_from_standard = request.POST.get('deviation_from_standard', 'no')
    opinion_required = request.POST.get('opinion_required', 'no')
    return_sample = request.POST.get('return_sample', 'no')
    type_of_statement_of_conformity = request.POST.get('type_of_statement_of_conformity', '')

    if not customer_id or not receiving_date or not delivery_date:
        messages.error(request, 'Customer, Receiving Date and Delivery Date are required.')
        return redirect('trf_list')

    trf = TRF.objects.create(
        trf_id=generate_trf_id(),
        customer_id=customer_id,
        customer_contact_id=contact_id,
        receiving_date=receiving_date,
        delivery_date=delivery_date,
        statement_of_conformity=statement_of_conformity,
        deviation_from_standard=deviation_from_standard,
        opinion_required=opinion_required,
        return_sample=return_sample,
        type_of_statement_of_conformity=type_of_statement_of_conformity,
        status='trf_generated',
        created_by=request.user,
    )

    messages.success(request, f'TRF {trf.trf_id} created successfully.')
    return redirect('trf_detail', pk=trf.id)


def _apply_trf_signoff(trf, field_prefix, user_id_raw, default_user=None, force_default=False):
    """Update a `<prefix>_by` and `<prefix>_at` pair on TRF cleanly."""
    by_attr = f"{field_prefix}_by_id"
    at_attr = f"{field_prefix}_at"
    prev_id = getattr(trf, by_attr)

    if user_id_raw is not None:
        new_id = int(user_id_raw) if str(user_id_raw).strip() else None
        setattr(trf, by_attr, new_id)
        if not new_id:
            setattr(trf, at_attr, None)
        elif new_id != prev_id or not getattr(trf, at_attr):
            setattr(trf, at_attr, timezone.now())

    if force_default and not getattr(trf, by_attr) and default_user:
        setattr(trf, f"{field_prefix}_by", default_user)
        setattr(trf, at_attr, timezone.now())


@login_required
@role_required('trf_edit')
def trf_update(request, pk):
    trf = get_object_or_404(TRF, pk=pk)
    if request.method == 'POST':
        trf.customer_id = request.POST.get('customer', trf.customer_id)
        trf.customer_contact_id = request.POST.get('customer_contact') or None
        trf.receiving_date = request.POST.get('receiving_date', trf.receiving_date)
        trf.delivery_date = request.POST.get('delivery_date', trf.delivery_date)
        trf.statement_of_conformity = request.POST.get('statement_of_conformity', trf.statement_of_conformity)
        trf.deviation_from_standard = request.POST.get('deviation_from_standard', trf.deviation_from_standard)
        trf.opinion_required = request.POST.get('opinion_required', trf.opinion_required)
        trf.return_sample = request.POST.get('return_sample', trf.return_sample)
        trf.type_of_statement_of_conformity = request.POST.get('type_of_statement_of_conformity', trf.type_of_statement_of_conformity)

        new_status = request.POST.get('status')
        if new_status in dict(TRF.STATUS_CHOICES):
            trf.status = new_status

        _apply_trf_signoff(
            trf, 'received', request.POST.get('received_by'),
            default_user=request.user,
            force_default=(trf.status in ('received', 'trf_in_process', 'completed')),
        )
        _apply_trf_signoff(trf, 'reviewed', request.POST.get('reviewed_by'))
        _apply_trf_signoff(
            trf, 'completed', request.POST.get('completed_by'),
            default_user=request.user,
            force_default=(trf.status == 'completed'),
        )

        trf.save()
        messages.success(request, f'TRF {trf.trf_id} updated successfully.')
    return redirect('trf_detail', pk=trf.id)


@login_required
@role_required('trf_delete')
def trf_delete(request, pk):
    trf = get_object_or_404(TRF, pk=pk)
    if request.method == 'POST':
        trf_id = trf.trf_id
        trf.delete()
        messages.success(request, f'TRF {trf_id} deleted successfully.')
    return redirect('trf_list')


@login_required
@role_required('trf_view')
def trf_detail(request, pk):
    trf = get_object_or_404(
        TRF.objects.select_related(
            'customer', 'customer_contact', 'created_by',
            'received_by', 'reviewed_by', 'completed_by', 'quotation'
        ).prefetch_related('job_cards__laboratory'),
        pk=pk
    )
    parent_samples = trf.samples.filter(parent_sample__isnull=True).prefetch_related('components', 'sample_tests__test')
    components = trf.samples.filter(parent_sample__isnull=False).select_related('parent_sample').prefetch_related('sample_tests__test')
    all_tests = Test.objects.select_related('test_type', 'laboratory').order_by('test_title')
    customers = Customer.objects.filter(is_active=True).order_by('customer_name')
    sample_types = SampleType.objects.all().order_by('name')
    staff_users = User.objects.filter(is_active=True).order_by('first_name', 'last_name', 'email')

    return render(request, 'lab/jobs/trf_detail.html', {
        'trf': trf,
        'parent_samples': parent_samples,
        'components': components,
        'all_tests': all_tests,
        'customers': customers,
        'sample_types': sample_types,
        'staff_users': staff_users,
        'trf_status_choices': TRF.STATUS_CHOICES,
    })


@login_required
@role_required('trf_edit')
def sample_create(request, trf_id):
    trf = get_object_or_404(TRF, pk=trf_id)
    if request.method != 'POST':
        return redirect('trf_detail', pk=trf.id)

    description = request.POST.get('sample_description', '').strip()
    sample_type = request.POST.get('sample_type', '').strip()
    sample_color = request.POST.get('sample_color', '').strip()
    sample_reference = request.POST.get('sample_reference', '').strip()
    parent_sample_id = request.POST.get('parent_sample') or None
    special_requirements = request.POST.get('special_requirements', '').strip()

    appropriate_sample_size = request.POST.get('appropriate_sample_size', 'yes')
    availability_of_resources = request.POST.get('availability_of_resources', 'yes')
    capability = request.POST.get('capability', 'yes')

    # Dynamic specifications JSON
    spec_names = request.POST.getlist('spec_name[]')
    spec_values = request.POST.getlist('spec_value[]')
    specifications = {}
    for name, val in zip(spec_names, spec_values):
        if name.strip():
            specifications[name.strip()] = val.strip()

    sample = Sample.objects.create(
        sample_id=generate_sample_id(),
        trf=trf,
        parent_sample_id=parent_sample_id,
        sample_description=description,
        sample_type=sample_type,
        sample_color=sample_color,
        sample_reference=sample_reference,
        sample_image1=request.FILES.get('sample_image1'),
        sample_image2=request.FILES.get('sample_image2'),
        special_requirements=special_requirements,
        appropriate_sample_size=appropriate_sample_size,
        availability_of_resources=availability_of_resources,
        capability=capability,
        specifications=specifications,
    )

    # Attach tests if selected
    test_ids = request.POST.getlist('tests[]')
    for tid in test_ids:
        test = Test.objects.filter(id=tid).first()
        if test:
            SampleTest.objects.create(
                sample=sample,
                test=test,
                price=test.price_pkr or 0,
                status='pending'
            )

    trf.calculate_grand_total()
    messages.success(request, f'Sample {sample.sample_id} added successfully.')
    return redirect('trf_detail', pk=trf.id)


@login_required
@role_required(['sample_delete', 'trf_edit'])
def sample_delete(request, pk):
    sample = get_object_or_404(Sample, pk=pk)
    trf_id = sample.trf.id
    if request.method == 'POST':
        sample.delete()
        trf = TRF.objects.get(id=trf_id)
        trf.calculate_grand_total()
        messages.success(request, 'Sample removed successfully.')
    return redirect('trf_detail', pk=trf_id)


@login_required
@role_required('trf_edit')
def sample_add_tests(request, sample_id):
    sample = get_object_or_404(Sample, pk=sample_id)
    if request.method == 'POST':
        test_ids = request.POST.getlist('tests[]')
        added_count = 0
        for tid in test_ids:
            test = Test.objects.filter(id=tid).first()
            if test and not SampleTest.objects.filter(sample=sample, test=test).exists():
                SampleTest.objects.create(
                    sample=sample,
                    test=test,
                    price=test.price_pkr or 0,
                    status='pending'
                )
                added_count += 1
        sample.trf.calculate_grand_total()
        messages.success(request, f'{added_count} test(s) added to {sample.sample_id}.')
    return redirect('trf_detail', pk=sample.trf.id)


@login_required
@role_required(['sample_delete', 'trf_edit'])
def sample_test_delete(request, pk):
    st = get_object_or_404(SampleTest, pk=pk)
    trf = st.sample.trf
    if request.method == 'POST':
        st.delete()
        trf.calculate_grand_total()
        messages.success(request, 'Test removed from sample.')
    return redirect('trf_detail', pk=trf.id)


@login_required
@role_required(['trf_receive', 'trf_edit'])
def trf_mark_received(request, pk):
    trf = get_object_or_404(TRF, pk=pk)
    if request.method == 'POST':
        created_cards = generate_job_cards_for_trf(trf, user=request.user)
        if created_cards:
            messages.success(request, f'TRF marked as received! {len(created_cards)} Job Card(s) generated successfully.')
        else:
            messages.info(request, 'TRF marked as received. (Note: No tests found to generate Job Cards yet).')
    return redirect('trf_detail', pk=trf.id)


@login_required
@role_required(['trf_review', 'trf_edit'])
def trf_mark_reviewed(request, pk):
    trf = get_object_or_404(TRF, pk=pk)
    if request.method == 'POST':
        trf.reviewed_by = request.user
        trf.reviewed_at = timezone.now()
        trf.save(update_fields=['reviewed_by', 'reviewed_at', 'updated_at'])
        messages.success(request, f'TRF {trf.trf_id} marked as Reviewed by {request.user.full_name}.')
    return redirect('trf_detail', pk=trf.id)


@login_required
@role_required(['trf_close', 'trf_edit'])
def trf_mark_completed(request, pk):
    trf = get_object_or_404(TRF, pk=pk)
    if request.method == 'POST':
        trf.status = 'completed'
        trf.completed_by = request.user
        trf.completed_at = timezone.now()
        if not trf.received_by:
            trf.received_by = request.user
            trf.received_at = timezone.now()
        trf.save(update_fields=['status', 'completed_by', 'completed_at', 'received_by', 'received_at', 'updated_at'])
        messages.success(request, f'TRF {trf.trf_id} marked as Completed by {request.user.full_name}.')
    return redirect('trf_detail', pk=trf.id)


@login_required
def get_customer_contacts(request, customer_id):
    contacts = CustomerContact.objects.filter(customer_id=customer_id).values('id', 'contact_person', 'phone', 'email')
    return JsonResponse({'contacts': list(contacts)})
