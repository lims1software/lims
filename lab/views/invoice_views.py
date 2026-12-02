from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.contrib import messages
from django.http import JsonResponse
from accounts.decorators import role_required
from ..models import Customer, TRF, Invoice, InvoiceReceipt
from ..utils import generate_invoice_no


@login_required
@role_required('invoice_view')
def invoice_list(request):
    search_query = request.GET.get('search', '').strip()
    status_filter = request.GET.get('status', '').strip()
    per_page = request.GET.get('entries', '10')

    try:
        per_page = int(per_page)
        if per_page not in [10, 25, 50, 100]:
            per_page = 10
    except (ValueError, TypeError):
        per_page = 10

    invoices = Invoice.objects.select_related('customer', 'created_by').prefetch_related('trfs', 'receipts').order_by('-id')

    if search_query:
        invoices = invoices.filter(
            Q(invoice_no__icontains=search_query) |
            Q(customer__customer_name__icontains=search_query) |
            Q(trfs__trf_id__icontains=search_query)
        ).distinct()

    if status_filter:
        invoices = invoices.filter(status=status_filter)

    paginator = Paginator(invoices, per_page)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Customers for Generate Invoice dropdown
    customers = Customer.objects.filter(is_active=True).order_by('customer_name')

    # Invoices for Add Receipt dropdown (unpaid or partially paid)
    unpaid_invoices = Invoice.objects.exclude(status='paid').select_related('customer').order_by('-id')

    # All unbilled received/in-process/completed TRFs
    unbilled_trfs = TRF.objects.filter(invoice__isnull=True).exclude(status__in=['draft', 'cancelled']).select_related('customer').order_by('-id')

    return render(request, 'lab/jobs/invoice_list.html', {
        'page_obj': page_obj,
        'customers': customers,
        'unpaid_invoices': unpaid_invoices,
        'unbilled_trfs': unbilled_trfs,
        'search_query': search_query,
        'status_filter': status_filter,
        'entries': per_page,
    })


@login_required
@role_required(['invoice_view', 'invoice_create'])
def invoice_get_customer_trfs(request):
    """
    AJAX endpoint returning received/eligible unbilled TRFs for a selected customer.
    """
    customer_id = request.GET.get('customer_id')
    if not customer_id:
        return JsonResponse({'trfs': []})

    trfs = TRF.objects.filter(
        customer_id=customer_id,
        invoice__isnull=True
    ).exclude(status__in=['draft', 'cancelled']).order_by('-id')

    data = [
        {
            'id': t.id,
            'trf_id': t.trf_id,
            'grand_total': float(t.grand_total or 0),
            'status': t.get_status_display(),
            'receiving_date': t.receiving_date.strftime('%Y-%m-%d') if t.receiving_date else '—',
        }
        for t in trfs
    ]
    return JsonResponse({'trfs': data})


@login_required
@role_required('invoice_create')
def invoice_create(request):
    if request.method != 'POST':
        return redirect('invoice_list')

    customer_id = request.POST.get('customer')
    trf_ids = request.POST.getlist('trf_ids[]')
    remarks = request.POST.get('remarks', '').strip()

    if not customer_id:
        messages.error(request, 'Please select a customer.')
        return redirect('invoice_list')

    customer = get_object_or_404(Customer, id=customer_id)

    if not trf_ids:
        messages.error(request, 'Please select at least one TRF to generate an invoice.')
        return redirect('invoice_list')

    # Validate selected TRFs belong to this customer and are not already invoiced
    valid_trfs = TRF.objects.filter(
        id__in=trf_ids,
        customer=customer,
        invoice__isnull=True
    )

    if not valid_trfs.exists():
        messages.error(request, 'Selected TRFs are either already invoiced or invalid.')
        return redirect('invoice_list')

    invoice = Invoice.objects.create(
        invoice_no=generate_invoice_no(),
        customer=customer,
        remarks=remarks,
        created_by=request.user,
    )

    # Attach TRFs to this invoice
    valid_trfs.update(invoice=invoice)

    # Calculate and store totals
    invoice.calculate_totals()

    messages.success(request, f'Invoice {invoice.invoice_no} generated successfully for {customer.customer_name}.')
    return redirect('invoice_list')


@login_required
@role_required('invoice_receipt')
def invoice_receipt_add(request):
    if request.method != 'POST':
        return redirect('invoice_list')

    invoice_id = request.POST.get('invoice_id')
    amount_str = request.POST.get('amount', '').strip()
    remarks = request.POST.get('remarks', '').strip()
    receipt_file = request.FILES.get('receipt_file')

    if not invoice_id:
        messages.error(request, 'Please select an invoice.')
        return redirect('invoice_list')

    invoice = get_object_or_404(Invoice, id=invoice_id)

    if not amount_str:
        messages.error(request, 'Please enter the receipt amount.')
        return redirect('invoice_list')

    try:
        amount = Decimal(amount_str)
        if amount <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        messages.error(request, 'Please enter a valid positive amount.')
        return redirect('invoice_list')

    if not receipt_file:
        messages.error(request, 'Please upload a receipt document or image.')
        return redirect('invoice_list')

    # Generate sequential receipt identifier
    receipt_count = invoice.receipts.count() + 1
    receipt_no = f"REC-{invoice.invoice_no}-{receipt_count:02d}"

    receipt = InvoiceReceipt.objects.create(
        invoice=invoice,
        receipt_no=receipt_no,
        receipt_file=receipt_file,
        amount=amount,
        remarks=remarks,
        created_by=request.user,
    )

    messages.success(request, f'Receipt of PKR {amount:,.0f} attached to Invoice {invoice.invoice_no}.')
    return redirect('invoice_list')


@login_required
@role_required('invoice_view')
def invoice_detail(request, pk):
    invoice = get_object_or_404(
        Invoice.objects.select_related('customer', 'created_by')
        .prefetch_related('trfs__samples__sample_tests__test', 'receipts__created_by'),
        pk=pk
    )
    return render(request, 'lab/jobs/invoice_detail.html', {
        'invoice': invoice,
    })


@login_required
@role_required('invoice_edit')
def invoice_delete(request, pk):
    if request.method == 'POST':
        invoice = get_object_or_404(Invoice, pk=pk)
        i_no = invoice.invoice_no
        # Detach linked TRFs so they are available for future invoicing
        invoice.trfs.update(invoice=None)
        invoice.delete()
        messages.success(request, f'Invoice {i_no} deleted successfully.')
    return redirect('invoice_list')
