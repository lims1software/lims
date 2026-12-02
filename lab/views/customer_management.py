

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from accounts.decorators import role_required

from ..models import Customer, CustomerContact
from ..forms import CustomerForm, CustomerContactForm


# =============================== Customer ===============================

@login_required
@role_required('customer_view')
def customer_management(request):
    customers = list(
        Customer.objects
        .select_related('parent_company')
        .prefetch_related('contacts')
        .order_by('-id')
    )

    # Har customer ke saath uska pre-filled edit form attach karo
    for customer in customers:
        customer.edit_form = CustomerForm(instance=customer)

    form = CustomerForm()

    return render(
        request,
        'lab/customer_management/customer_management.html',
        {
            'customers': customers,
            'customer_form': form,
        }
    )


@login_required
@role_required('customer_create')
def customer_create(request):
    if request.method != 'POST':
        return redirect('customer_management')

    form = CustomerForm(request.POST, request.FILES)

    if form.is_valid():
        form.save()

        return JsonResponse({
            'success': True,
            'message': 'Customer created successfully.',
        })

    return JsonResponse({
        'success': False,
        'errors': form.errors.get_json_data(),
    }, status=400)


@login_required
@role_required('customer_edit')
def customer_edit(request, pk):
    customer = get_object_or_404(Customer, pk=pk)

    if request.method != 'POST':
        return redirect('customer_management')

    form = CustomerForm(
        request.POST,
        request.FILES,
        instance=customer
    )

    if not form.is_valid():
        return JsonResponse({
            'success': False,
            'errors': form.errors.get_json_data(),
        }, status=400)

    form.save()

    return JsonResponse({
        'success': True,
        'message': 'Customer updated successfully.',
    })


@login_required
@role_required('customer_delete')
def customer_delete(request, pk):
    if request.method != 'POST':
        return redirect('customer_management')

    customer = get_object_or_404(Customer, pk=pk)
    customer.delete()

    return redirect('customer_management')


# =============================== Customer Contact ===============================

@login_required
@role_required('customer_contact_view')
def customer_contact_management(request):
    contacts = (
        CustomerContact.objects
        .select_related('customer', 'designation')
        .order_by('-id')
    )

    form = CustomerContactForm()

    return render(
        request,
        'lab/customer_management/customer_contact_management.html',
        {
            'contacts': contacts,
            'contact_form': form,
        }
    )


@login_required
@role_required('customer_contact_create')
def customer_contact_create(request):
    if request.method != 'POST':
        return redirect('customer_contact_management')

    form = CustomerContactForm(request.POST)

    if form.is_valid():
        form.save()

        return JsonResponse({
            'success': True,
            'message': 'Contact created successfully.',
        })

    return JsonResponse({
        'success': False,
        'errors': form.errors.get_json_data(),
    }, status=400)


@login_required
@role_required('customer_contact_edit')
def customer_contact_edit(request, pk):
    contact = get_object_or_404(CustomerContact, pk=pk)

    if request.method != 'POST':
        return redirect('customer_contact_management')

    form = CustomerContactForm(
        request.POST,
        instance=contact
    )

    if not form.is_valid():
        return JsonResponse({
            'success': False,
            'errors': form.errors.get_json_data(),
        }, status=400)

    form.save()

    return JsonResponse({
        'success': True,
        'message': 'Contact updated successfully.',
    })


@login_required
@role_required('customer_contact_delete')
def customer_contact_delete(request, pk):
    if request.method != 'POST':
        return redirect('customer_contact_management')

    contact = get_object_or_404(CustomerContact, pk=pk)
    contact.delete()

    return redirect('customer_contact_management')

