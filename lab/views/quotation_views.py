from decimal import Decimal
from datetime import date, timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.contrib import messages
from django.utils import timezone
from accounts.decorators import role_required
from ..models import (
    Quotation, QuotationItem, QuotationRevision, QuotationRevisionItem,
    Customer, CustomerContact, Test, TRF, Sample, SampleTest, JobCard, JobCardItem,
    SampleType
)
from ..utils import generate_quotation_no, generate_trf_id, generate_sample_id, generate_job_card_no


@login_required
@role_required('quotation_view')
def quotation_list(request):
    search_query = request.GET.get('search', '').strip()
    status_filter = request.GET.get('status', '').strip()

    quotations = Quotation.objects.select_related('customer', 'customer_contact', 'created_by').order_by('-id')

    if search_query:
        quotations = quotations.filter(
            Q(quotation_no__icontains=search_query) |
            Q(customer__customer_name__icontains=search_query)
        )

    if status_filter:
        quotations = quotations.filter(status=status_filter)

    paginator = Paginator(quotations, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    customers = Customer.objects.filter(is_active=True).order_by('customer_name')
    all_tests = Test.objects.all().order_by('test_title')

    return render(request, 'lab/jobs/quotation_list.html', {
        'page_obj': page_obj,
        'customers': customers,
        'all_tests': all_tests,
        'search_query': search_query,
        'status_filter': status_filter,
    })


@login_required
@role_required('quotation_create')
def quotation_create(request):
    if request.method != 'POST':
        return redirect('quotation_list')

    customer_id = request.POST.get('customer')
    contact_id = request.POST.get('customer_contact') or None
    valid_until = request.POST.get('valid_until') or None
    terms = request.POST.get('terms_and_conditions', '')
    remarks = request.POST.get('remarks', '')
    discount_val = request.POST.get('discount_percentage') or '0'
    try:
        discount_pct = Decimal(str(discount_val))
    except Exception:
        discount_pct = Decimal('0')

    apply_tax = request.POST.get('apply_tax') in ['on', 'true', '1', True]
    tax_val = request.POST.get('tax_percentage') or '0'
    try:
        tax_pct = Decimal(str(tax_val)) if apply_tax else Decimal('0.00')
    except Exception:
        tax_pct = Decimal('0.00')

    customer = get_object_or_404(Customer, id=customer_id)
    if not discount_pct and customer.flat_discount:
        discount_pct = Decimal(str(customer.flat_discount))

    quotation = Quotation.objects.create(
        quotation_no=generate_quotation_no(),
        customer=customer,
        customer_contact_id=contact_id,
        valid_until=valid_until,
        discount_percentage=discount_pct,
        apply_tax=apply_tax,
        tax_percentage=tax_pct,
        terms_and_conditions=terms,
        remarks=remarks,
        status='draft',
        created_by=request.user,
    )

    test_ids = request.POST.getlist('test_ids[]')
    quantities = request.POST.getlist('quantities[]')
    descriptions = request.POST.getlist('descriptions[]')

    for tid, qty, desc in zip(test_ids, quantities, descriptions):
        if tid:
            test = Test.objects.filter(id=tid).first()
            if test:
                q = int(qty) if qty else 1
                price = test.price_pkr or 0
                QuotationItem.objects.create(
                    quotation=quotation,
                    test=test,
                    sample_description=desc or '',
                    unit_price=price,
                    quantity=q,
                )

    quotation.calculate_totals()
    messages.success(request, f'Quotation {quotation.quotation_no} created successfully.')
    return redirect('quotation_detail', pk=quotation.id)


@login_required
@role_required('quotation_view')
def quotation_detail(request, pk):
    quotation = get_object_or_404(
        Quotation.objects.select_related('customer', 'customer_contact', 'created_by'),
        pk=pk
    )
    items = list(quotation.items.select_related('test__laboratory', 'test__test_type').all())
    customers = Customer.objects.filter(is_active=True).order_by('customer_name')
    converted_trf = quotation.trfs.first() if quotation.status == 'converted' else None

    # Calculate status & progress for each item
    for item in items:
        st = item.sample_tests.first()
        if not st and converted_trf:
            st = SampleTest.objects.filter(sample__trf=converted_trf, test=item.test).exclude(status='cancelled').first()
        item.sample_test_obj = st

        if item.status == 'cancelled':
            item.effective_status = 'cancelled'
        elif st:
            item.effective_status = st.status
        else:
            item.effective_status = 'pending'

        # Check if completed in lab (cannot cancel completed test)
        item.is_completed_in_lab = (item.effective_status == 'completed')

    revisions = quotation.revisions.prefetch_related('items__test', 'created_by').all()
    all_tests = Test.objects.select_related('laboratory', 'test_type').order_by('test_title')
    sample_types = SampleType.objects.all().order_by('name')

    today_date = date.today().isoformat()
    default_delivery_date = (date.today() + timedelta(days=5)).isoformat()

    return render(request, 'lab/jobs/quotation_detail.html', {
        'quotation': quotation,
        'items': items,
        'customers': customers,
        'converted_trf': converted_trf,
        'revisions': revisions,
        'all_tests': all_tests,
        'sample_types': sample_types,
        'today_date': today_date,
        'default_delivery_date': default_delivery_date,
    })


@login_required
@role_required('quotation_edit')
def quotation_status_update(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    if quotation.status == 'converted':
        messages.warning(request, 'Converted quotation status cannot be modified.')
        return redirect('quotation_detail', pk=quotation.id)

    if request.method == 'POST':
        new_status = request.POST.get('status', '').strip().lower()
        valid_choices = dict(Quotation.STATUS_CHOICES)
        if new_status in ['draft', 'sent', 'approved', 'rejected']:
            quotation.status = new_status
            quotation.save(update_fields=['status', 'updated_at'])
            display_name = valid_choices.get(new_status, new_status.title())
            messages.success(request, f'Quotation status changed to "{display_name}".')
        else:
            messages.error(request, 'Invalid status selected.')

    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('quotation_detail', pk=quotation.id)


@login_required
@role_required('quotation_edit')
def quotation_update(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    if quotation.status == 'converted':
        messages.warning(request, 'Converted quotation cannot be modified.')
        return redirect('quotation_detail', pk=quotation.id)

    if request.method == 'POST':
        contact_id = request.POST.get('customer_contact') or None
        valid_until = request.POST.get('valid_until') or None
        status = request.POST.get('status', quotation.status)
        terms = request.POST.get('terms_and_conditions', quotation.terms_and_conditions)
        remarks = request.POST.get('remarks', quotation.remarks)
        discount_val = request.POST.get('discount_percentage') or '0'
        try:
            discount_pct = Decimal(str(discount_val))
        except Exception:
            discount_pct = quotation.discount_percentage

        apply_tax = request.POST.get('apply_tax') in ['on', 'true', '1', True]
        tax_val = request.POST.get('tax_percentage') or '0'
        try:
            tax_pct = Decimal(str(tax_val)) if apply_tax else Decimal('0.00')
        except Exception:
            tax_pct = quotation.tax_percentage if apply_tax else Decimal('0.00')

        quotation.customer_contact_id = contact_id
        quotation.valid_until = valid_until
        quotation.status = status
        quotation.terms_and_conditions = terms
        quotation.remarks = remarks
        quotation.discount_percentage = discount_pct
        quotation.apply_tax = apply_tax
        quotation.tax_percentage = tax_pct
        quotation.save()
        quotation.calculate_totals()
        messages.success(request, f'Quotation {quotation.quotation_no} updated successfully.')
    return redirect('quotation_detail', pk=quotation.id)


@login_required
@role_required(['trf_create', 'quotation_edit'])
def quotation_convert_to_trf(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    if quotation.status == 'converted':
        messages.warning(request, 'This quotation has already been converted to a TRF.')
        return redirect('quotation_detail', pk=quotation.id)

    if request.method == 'POST':
        # Contact
        contact_id = request.POST.get('customer_contact')
        customer_contact = None
        if contact_id:
            customer_contact = CustomerContact.objects.filter(id=contact_id, customer=quotation.customer).first()
        if not customer_contact:
            customer_contact = quotation.customer_contact

        # Dates
        today = date.today()
        receiving_date_str = request.POST.get('receiving_date')
        delivery_date_str = request.POST.get('delivery_date')
        try:
            receiving_date = date.fromisoformat(receiving_date_str) if receiving_date_str else today
        except Exception:
            receiving_date = today

        try:
            delivery_date = date.fromisoformat(delivery_date_str) if delivery_date_str else (today + timedelta(days=5))
        except Exception:
            delivery_date = today + timedelta(days=5)

        # TRF Conformity / Requirements fields
        statement_of_conformity = request.POST.get('statement_of_conformity', 'no')
        deviation_from_standard = request.POST.get('deviation_from_standard', 'no')
        opinion_required = request.POST.get('opinion_required', 'no')
        return_sample = request.POST.get('return_sample', 'no')
        type_of_statement_of_conformity = request.POST.get('type_of_statement_of_conformity', '').strip()

        # Sample Details
        sample_desc = request.POST.get('sample_description', '').strip()
        sample_type = request.POST.get('sample_type', '').strip()
        sample_color = request.POST.get('sample_color', '').strip()
        sample_reference = request.POST.get('sample_reference', '').strip()
        special_requirements = request.POST.get('special_requirements', '').strip()

        # Create TRF
        trf = TRF.objects.create(
            trf_id=generate_trf_id(),
            customer=quotation.customer,
            customer_contact=customer_contact,
            receiving_date=receiving_date,
            delivery_date=delivery_date,
            statement_of_conformity=statement_of_conformity,
            deviation_from_standard=deviation_from_standard,
            opinion_required=opinion_required,
            return_sample=return_sample,
            type_of_statement_of_conformity=type_of_statement_of_conformity,
            status='trf_generated',
            quotation=quotation,
            created_by=request.user,
        )

        # Create a base sample with all items from the quotation
        sample = Sample.objects.create(
            sample_id=generate_sample_id(),
            trf=trf,
            sample_description=sample_desc,
            sample_type=sample_type,
            sample_color=sample_color,
            sample_reference=sample_reference,
            special_requirements=special_requirements,
        )

        for item in quotation.items.filter(status='active'):
            SampleTest.objects.create(
                sample=sample,
                test=item.test,
                price=item.unit_price,
                status='pending',
                quotation_item=item
            )

        trf.calculate_grand_total()

        quotation.status = 'converted'
        quotation.save(update_fields=['status'])

        messages.success(request, f'Quotation {quotation.quotation_no} successfully converted to TRF {trf.trf_id}!')
        return redirect('trf_detail', pk=trf.id)

    return redirect(f"{redirect('quotation_detail', pk=quotation.id).url}?convert=1")


@login_required
@role_required(['quotation_edit', 'trf_edit'])
def quotation_revise_scope(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)

    if request.method != 'POST':
        return redirect('quotation_detail', pk=quotation.id)

    reason = request.POST.get('reason', '').strip()
    cancel_item_ids = request.POST.getlist('cancel_items[]')
    add_test_ids = request.POST.getlist('add_test_ids[]')
    add_quantities = request.POST.getlist('add_quantities[]')
    add_descriptions = request.POST.getlist('add_descriptions[]')

    # Filter out empty additions robustly
    valid_adds = []
    for i, tid in enumerate(add_test_ids):
        if tid.strip():
            qty = add_quantities[i] if i < len(add_quantities) else '1'
            desc = add_descriptions[i] if i < len(add_descriptions) else ''
            valid_adds.append((tid, qty, desc))

    if not cancel_item_ids and not valid_adds:
        messages.warning(request, 'No scope changes were specified. Please select tests to remove or add new tests.')
        return redirect('quotation_detail', pk=quotation.id)

    # 1. Validation: Prevent cancelling tests that are already completed in lab
    items_to_cancel = []
    trf = quotation.trfs.first() if quotation.status == 'converted' else None

    for item_id in cancel_item_ids:
        item = quotation.items.filter(id=item_id, status='active').first()
        if not item:
            continue

        st = item.sample_tests.first()
        if not st and trf:
            st = SampleTest.objects.filter(sample__trf=trf, test=item.test).exclude(status='cancelled').first()

        if st:
            if st.status == 'completed':
                messages.error(request, f"Cannot cancel test '{item.test.test_title}': It has already been COMPLETED in the lab!")
                return redirect('quotation_detail', pk=quotation.id)

            completed_jci = st.job_card_items.filter(status='completed').first()
            if completed_jci:
                messages.error(request, f"Cannot cancel test '{item.test.test_title}': It has already been COMPLETED in Job Card {completed_jci.job_card.job_card_no}!")
                return redirect('quotation_detail', pk=quotation.id)

        items_to_cancel.append((item, st))

    # 2. Determine revision number
    last_rev = quotation.revisions.first()
    next_rev_no = (last_rev.revision_no + 1) if last_rev else 1

    # 3. Create Revision Record
    revision = QuotationRevision.objects.create(
        quotation=quotation,
        revision_no=next_rev_no,
        reason=reason,
        previous_subtotal=quotation.subtotal,
        previous_grand_total=quotation.grand_total,
        created_by=request.user,
    )

    # 4. Process Cancellations (- tests)
    cancelled_count = 0
    for item, st in items_to_cancel:
        item.status = 'cancelled'
        item.cancellation_reason = reason
        item.cancelled_at = timezone.now()
        item.save()

        QuotationRevisionItem.objects.create(
            revision=revision,
            action='removed',
            test=item.test,
            sample_description=item.sample_description,
            unit_price=item.unit_price,
            quantity=item.quantity,
            total_price=item.total_price,
            remarks=reason
        )
        cancelled_count += 1

        if st:
            st.status = 'cancelled'
            st.save()

            for jci in st.job_card_items.all():
                jci.status = 'cancelled'
                jci.remarks = reason
                jci.save()

                # Check if JobCard now has all active items completed
                active_jc_items = jci.job_card.items.exclude(status='cancelled')
                if active_jc_items.exists() and active_jc_items.filter(status='completed').count() == active_jc_items.count():
                    jci.job_card.status = 'completed'
                    jci.job_card.save()

    # 5. Process Additions (+ tests)
    added_count = 0
    primary_sample = trf.samples.first() if trf else None

    for tid, qty_str, desc in valid_adds:
        test_obj = Test.objects.filter(id=tid).first()
        if not test_obj:
            continue
        try:
            qty = int(qty_str) if qty_str and int(qty_str) > 0 else 1
        except ValueError:
            qty = 1

        price = test_obj.price_pkr or Decimal('0.00')

        new_item = QuotationItem.objects.create(
            quotation=quotation,
            test=test_obj,
            sample_description=desc or '',
            unit_price=price,
            quantity=qty,
            status='active'
        )

        QuotationRevisionItem.objects.create(
            revision=revision,
            action='added',
            test=test_obj,
            sample_description=desc or '',
            unit_price=price,
            quantity=qty,
            total_price=price * qty,
            remarks=''
        )
        added_count += 1

        # If already converted to TRF, reflect in TRF & Job Card
        if trf and primary_sample:
            st = SampleTest.objects.create(
                sample=primary_sample,
                test=test_obj,
                price=price,
                status='pending',
                quotation_item=new_item
            )

            if trf.job_cards.exists():
                lab = test_obj.laboratory
                jc = trf.job_cards.filter(laboratory=lab).first()
                if not jc:
                    jc = JobCard.objects.create(
                        job_card_no=generate_job_card_no(),
                        trf=trf,
                        laboratory=lab,
                        status='in_progress',
                        delivery_date=trf.delivery_date,
                        created_by=request.user,
                    )
                elif jc.status == 'completed':
                    jc.status = 'in_progress'
                    jc.save(update_fields=['status'])

                JobCardItem.objects.create(
                    job_card=jc,
                    sample_test=st,
                    status='pending',
                    remarks=''
                )

    # 6. Recalculate totals
    quotation.calculate_totals()

    if trf:
        trf.calculate_grand_total()
        if trf.status == 'completed' and SampleTest.objects.filter(sample__trf=trf, status='pending').exists():
            trf.status = 'trf_in_process'
            trf.save(update_fields=['status'])

    revision.revised_subtotal = quotation.subtotal
    revision.revised_grand_total = quotation.grand_total
    revision.net_adjustment = revision.revised_grand_total - revision.previous_grand_total
    revision.save()

    messages.success(request, f"Revision Rev-{next_rev_no} applied successfully.")
    return redirect('quotation_detail', pk=quotation.id)


@login_required
@role_required('quotation_delete')
def quotation_delete(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    if request.method == 'POST':
        q_no = quotation.quotation_no
        quotation.delete()
        messages.success(request, f'Quotation {q_no} deleted successfully.')
    return redirect('quotation_list')
