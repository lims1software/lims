from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.db.models import Q
from accounts.decorators import role_required
from lab.models import TestParameter, TestingUnit


@login_required
@role_required('test_parameter_view')
def test_parameter_list(request):
    """
    Master Textile Testing Parameter Register view.
    Allows searching, filtering by Category & Test Family, and managing dynamic test parameters.
    """
    search_query = request.GET.get('q', '').strip()
    category_filter = request.GET.get('category', '').strip()
    family_filter = request.GET.get('family', '').strip()

    params = TestParameter.objects.all().order_by('category', 'test_family', 'parameter_name')

    if search_query:
        params = params.filter(
            Q(parameter_name__icontains=search_query) |
            Q(test_family__icontains=search_query) |
            Q(common_unit__icontains=search_query) |
            Q(example_test_method__icontains=search_query) |
            Q(reporting_notes__icontains=search_query)
        )

    if category_filter:
        params = params.filter(category=category_filter)

    if family_filter:
        params = params.filter(test_family=family_filter)

    # Statistics for header cards
    total_count = TestParameter.objects.count()
    physical_count = TestParameter.objects.filter(category='Physical').count()
    rsl_count = TestParameter.objects.filter(category='RSL').count()
    comfort_count = TestParameter.objects.filter(category='Comfort').count()

    # Distinct families for dropdown filter
    distinct_families = TestParameter.objects.values_list('test_family', flat=True).distinct().order_by('test_family')
    distinct_families = [f for f in distinct_families if f]

    paginator = Paginator(params, 25)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    categories = TestParameter.CATEGORY_CHOICES
    output_types = TestParameter.OUTPUT_TYPE_CHOICES

    return render(request, 'lab/test_development/parameter_register.html', {
        'page_obj': page_obj,
        'search_query': search_query,
        'category_filter': category_filter,
        'family_filter': family_filter,
        'total_count': total_count,
        'physical_count': physical_count,
        'rsl_count': rsl_count,
        'comfort_count': comfort_count,
        'distinct_families': distinct_families,
        'categories': categories,
        'output_types': output_types,
        'units': TestingUnit.objects.order_by('name'),
    })


@login_required
@role_required('test_parameter_create')
def test_parameter_create(request):
    if request.method == 'POST':
        name = request.POST.get('parameter_name', '').strip()
        category = request.POST.get('category', 'Physical').strip()
        test_family = request.POST.get('test_family', '').strip()
        output_type = request.POST.get('output_type', 'Numerical').strip()
        common_unit = request.POST.get('common_unit', '').strip()
        alternative_units = request.POST.get('alternative_units', '').strip()
        example_test_method = request.POST.get('example_test_method', '').strip()
        reporting_notes = request.POST.get('reporting_notes', '').strip()

        if not name:
            messages.error(request, 'Parameter name is required.')
            return redirect('test_parameter_list')

        if TestParameter.objects.filter(parameter_name__iexact=name).exists():
            messages.error(request, f'A parameter with name "{name}" already exists.')
            return redirect('test_parameter_list')

        param = TestParameter.objects.create(
            parameter_name=name,
            category=category,
            test_family=test_family,
            output_type=output_type,
            common_unit=common_unit,
            alternative_units=alternative_units,
            example_test_method=example_test_method,
            reporting_notes=reporting_notes,
            is_active=True,
        )
        if common_unit:
            TestingUnit.objects.get_or_create(name=common_unit)
        messages.success(request, f'Parameter "{param.parameter_name}" successfully added to register.')
    return redirect('test_parameter_list')


@login_required
@role_required('test_parameter_edit')
def test_parameter_edit(request, pk):
    param = get_object_or_404(TestParameter, pk=pk)

    if request.method == 'GET':
        return JsonResponse({
            'id': param.id,
            'parameter_name': param.parameter_name,
            'category': param.category,
            'test_family': param.test_family,
            'output_type': param.output_type,
            'common_unit': param.common_unit,
            'alternative_units': param.alternative_units,
            'example_test_method': param.example_test_method,
            'reporting_notes': param.reporting_notes,
            'is_active': param.is_active,
        })

    if request.method == 'POST':
        name = request.POST.get('parameter_name', '').strip()
        if not name:
            messages.error(request, 'Parameter name is required.')
            return redirect('test_parameter_list')

        duplicate = TestParameter.objects.filter(parameter_name__iexact=name).exclude(pk=param.pk).exists()
        if duplicate:
            messages.error(request, f'Another parameter with name "{name}" already exists.')
            return redirect('test_parameter_list')

        param.parameter_name = name
        param.category = request.POST.get('category', param.category).strip()
        param.test_family = request.POST.get('test_family', '').strip()
        param.output_type = request.POST.get('output_type', param.output_type).strip()
        param.common_unit = request.POST.get('common_unit', '').strip()
        param.alternative_units = request.POST.get('alternative_units', '').strip()
        param.example_test_method = request.POST.get('example_test_method', '').strip()
        param.reporting_notes = request.POST.get('reporting_notes', '').strip()
        param.save()

        messages.success(request, f'Parameter "{param.parameter_name}" successfully updated.')
        return redirect('test_parameter_list')

    return redirect('test_parameter_list')


@login_required
@role_required('test_parameter_delete')
def test_parameter_delete(request, pk):
    param = get_object_or_404(TestParameter, pk=pk)
    if request.method == 'POST':
        name = param.parameter_name
        param.delete()
        messages.success(request, f'Parameter "{name}" removed from register.')
    return redirect('test_parameter_list')


@login_required
@role_required(['test_parameter_view', 'test_view', 'test_create', 'test_edit'])
def test_parameters_json(request):
    """
    API endpoint returning all active parameters grouped or listed for use in Test create/edit form.
    """
    category = request.GET.get('category')
    qs = TestParameter.objects.filter(is_active=True).order_by('category', 'parameter_name')
    if category:
        qs = qs.filter(category=category)

    data = [
        {
            'id': p.id,
            'name': p.parameter_name,
            'category': p.category,
            'test_family': p.test_family,
            'output_type': p.output_type,
            'unit': p.common_unit,
            'alt_units': p.alternative_units,
            'method': p.example_test_method,
            'notes': p.reporting_notes,
        }
        for p in qs
    ]
    return JsonResponse({'parameters': data})


@login_required
@role_required(['test_parameter_create', 'test_parameter_edit', 'test_create', 'test_edit'])
def testing_unit_create(request):
    """AJAX endpoint to create a new TestingUnit and return it."""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required'}, status=405)
    name = request.POST.get('name', '').strip()
    if not name:
        return JsonResponse({'success': False, 'error': 'Unit name is required.'}, status=400)
    existing = TestingUnit.objects.filter(name__iexact=name).first()
    if existing:
        return JsonResponse({'success': True, 'id': existing.id, 'name': existing.name, 'created': False})
    unit = TestingUnit.objects.create(name=name)
    return JsonResponse({'success': True, 'id': unit.id, 'name': unit.name, 'created': True})
