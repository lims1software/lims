
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from accounts.decorators import role_required

from ..models import ParentCompany
from ..forms import ParentCompanyForm


# =============================== Parent Company ===============================

@login_required
@role_required('parent_company_view')
def parent_company_management(request):
    parent_companies = ParentCompany.objects.order_by('name')
    form = ParentCompanyForm()

    user = request.user
    if user.is_superuser:
        can_edit   = True
        can_delete = True
    elif user.role:
        perms = user.role.page_permissions.values_list('url_name', flat=True)
        can_edit   = 'parent_company_edit'   in perms
        can_delete = 'parent_company_delete' in perms
    else:
        can_edit   = False
        can_delete = False

    return render(
        request,
        'lab/customer_management/parent_company_management.html',
        {
            'parent_companies': parent_companies,
            'parent_company_form': form,
            'can_edit_parent_companies':   can_edit,
            'can_delete_parent_companies': can_delete,
        }
    )


@login_required
@role_required('parent_company_create')
def parent_company_create(request):
    if request.method != 'POST':
        return redirect('parent_company_management')

    form = ParentCompanyForm(request.POST)

    if form.is_valid():
        form.save()

        return JsonResponse({
            'success': True,
            'message': 'Parent Company created successfully.',
        })

    return JsonResponse({
        'success': False,
        'errors': form.errors.get_json_data(),
    }, status=400)


@login_required
@role_required('parent_company_edit')
def parent_company_edit(request, pk):
    company = get_object_or_404(ParentCompany, pk=pk)

    if request.method != 'POST':
        return redirect('parent_company_management')

    form = ParentCompanyForm(
        request.POST,
        instance=company
    )

    if not form.is_valid():
        return JsonResponse({
            'success': False,
            'errors': form.errors.get_json_data(),
        }, status=400)

    form.save()

    return JsonResponse({
        'success': True,
        'message': 'Parent Company updated successfully.',
    })


@login_required
@role_required('parent_company_delete')
def parent_company_delete(request, pk):
    if request.method != 'POST':
        return redirect('parent_company_management')

    company = get_object_or_404(ParentCompany, pk=pk)
    company.delete()

    return redirect('parent_company_management')

