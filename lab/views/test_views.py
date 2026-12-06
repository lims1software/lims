from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.forms.models import model_to_dict
from django.http import JsonResponse
from accounts.decorators import role_required
from ..models import TestType, SampleType, Test, TestParameter, TestingUnit
from ..forms import TestTypeForm, SampleTypeForm, TestForm


# ========================= Test Type =========================
@login_required
@role_required('test_type_view')
def test_type_management(request):
    return render(request, 'lab/test_development/test_type_management.html', {
        'test_types': TestType.objects.all().order_by('name'),
        'form': TestTypeForm(),
    })


@login_required
@role_required('test_type_create')
def test_type_create(request):
    if request.method != 'POST':
        return redirect('test_type_management')
    form = TestTypeForm(request.POST)
    if form.is_valid():
        form.save()
        return JsonResponse({'success': True, 'message': 'Test type created successfully.'})
    return JsonResponse({'success': False, 'errors': form.errors.get_json_data()}, status=400)


@login_required
@role_required('test_type_edit')
def test_type_edit(request, test_type_id):
    obj = get_object_or_404(TestType, id=test_type_id)
    if request.method != 'POST':
        return redirect('test_type_management')
    form = TestTypeForm(request.POST, instance=obj)
    if not form.is_valid():
        return JsonResponse({'success': False, 'errors': form.errors.get_json_data()}, status=400)
    form.save()
    return JsonResponse({'success': True, 'message': 'Test type updated successfully.'})


@login_required
@role_required('test_type_delete')
def test_type_delete(request, test_type_id):
    obj = get_object_or_404(TestType, id=test_type_id)
    if request.method == 'POST':
        try:
            obj.delete()
        except Exception:
            messages.error(request, 'Is test type ke tests majood hain, pehle unhein delete karein.')
    return redirect('test_type_management')


# ========================= Sample Type =========================
@login_required
@role_required('sample_type_view')
def sample_type_management(request):
    sample_types = SampleType.objects.all().order_by('name')
    return render(request, 'lab/test_development/sample_type_management.html', {
        'sample_types': sample_types,
        'form': SampleTypeForm(),
    })


@login_required
@role_required('sample_type_create')
def sample_type_create(request):
    if request.method != 'POST':
        return redirect('sample_type_management')
    form = SampleTypeForm(request.POST)
    if form.is_valid():
        form.save()
        if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
            return JsonResponse({'success': True, 'message': 'Sample type created successfully.'})
        messages.success(request, 'Sample type created successfully.')
        return redirect('sample_type_management')
    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
        return JsonResponse({'success': False, 'errors': form.errors.get_json_data()}, status=400)
    messages.error(request, 'Error creating sample type. Please check the form.')
    return redirect('sample_type_management')


@login_required
@role_required('sample_type_edit')
def sample_type_edit(request, sample_type_id):
    obj = get_object_or_404(SampleType, id=sample_type_id)
    if request.method != 'POST':
        return redirect('sample_type_management')
    form = SampleTypeForm(request.POST, instance=obj)
    if not form.is_valid():
        if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
            return JsonResponse({'success': False, 'errors': form.errors.get_json_data()}, status=400)
        messages.error(request, 'Error updating sample type.')
        return redirect('sample_type_management')
    form.save()
    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
        return JsonResponse({'success': True, 'message': 'Sample type updated successfully.'})
    messages.success(request, 'Sample type updated successfully.')
    return redirect('sample_type_management')


@login_required
@role_required('sample_type_delete')
def sample_type_delete(request, sample_type_id):
    obj = get_object_or_404(SampleType, id=sample_type_id)
    if request.method == 'POST':
        try:
            name = obj.name
            obj.delete()
            messages.success(request, f'Sample type "{name}" deleted successfully.')
        except Exception:
            messages.error(request, 'Cannot delete this sample type as it is in use.')
    return redirect('sample_type_management')


# ========================= Test =========================
@login_required
@role_required('test_view')
def test_management(request):
    q = request.GET.get('q', '').strip()
    type_id = request.GET.get('test_type', '')
    tests = Test.objects.select_related('test_type', 'laboratory').order_by('-id')
    if q:
        tests = tests.filter(
            Q(test_title__icontains=q)
            | Q(description__icontains=q)
            | Q(numerical_notation__icontains=q)
        )
    if type_id:
        tests = tests.filter(test_type_id=type_id)

    page_obj = Paginator(tests, 10).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)

    return render(request, 'lab/test_development/test_management.html', {
        'page_obj': page_obj,
        'test_types': TestType.objects.all().order_by('name'),
        'master_parameters': TestParameter.objects.filter(is_active=True).order_by('category', 'parameter_name'),
        'units': TestingUnit.objects.order_by('name'),
        'form': TestForm(),
        'q': q,
        'type_id': type_id,
        'query_params': params.urlencode(),
    })


@login_required
@role_required('test_create')
def test_create(request):
    if request.method != 'POST':
        return redirect('test_management')
    form = TestForm(request.POST, request.FILES)
    if form.is_valid():
        test_obj = form.save(commit=False)
        param_names = request.POST.getlist('param_name[]')
        param_units = request.POST.getlist('param_unit[]')
        param_reqs = request.POST.getlist('param_requirement[]')
        params = []
        for n, u, r in zip(param_names, param_units, param_reqs):
            if n.strip():
                params.append({'name': n.strip(), 'unit': u.strip(), 'requirement': r.strip()})
        test_obj.parameters = params
        test_obj.save()
        form.save_m2m()
        return JsonResponse({'success': True, 'message': 'Test created successfully.'})
    return JsonResponse({'success': False, 'errors': form.errors.get_json_data()}, status=400)


@login_required
@role_required('test_edit')
def test_edit(request, pk):
    obj = get_object_or_404(Test, pk=pk)
    if request.method != 'POST':
        return redirect('test_management')
    form = TestForm(request.POST, request.FILES, instance=obj)
    if form.is_valid():
        test_obj = form.save(commit=False)
        param_names = request.POST.getlist('param_name[]')
        param_units = request.POST.getlist('param_unit[]')
        param_reqs = request.POST.getlist('param_requirement[]')
        params = []
        for n, u, r in zip(param_names, param_units, param_reqs):
            if n.strip():
                params.append({'name': n.strip(), 'unit': u.strip(), 'requirement': r.strip()})
        test_obj.parameters = params
        test_obj.save()
        form.save_m2m()
        return JsonResponse({'success': True, 'message': 'Test updated successfully.'})
    return JsonResponse({'success': False, 'errors': form.errors.get_json_data()}, status=400)


@login_required
@role_required('test_edit')
def test_data(request, pk):
    obj = get_object_or_404(Test, pk=pk)
    fields = [f for f in TestForm.Meta.fields if f not in ('operators', 'attachment')]
    data = model_to_dict(obj, fields=fields)
    data['operators'] = list(obj.operators.values_list('id', flat=True))
    data['test_type_name'] = obj.test_type.name if obj.test_type else ''
    data['laboratory_name'] = obj.laboratory.name if obj.laboratory else ''
    data['attachment_name'] = obj.attachment.name.split('/')[-1] if obj.attachment else ''
    data['parameters'] = obj.parameters or []
    return JsonResponse(data)


@login_required
@role_required('test_delete')
def test_delete(request, pk):
    obj = get_object_or_404(Test, pk=pk)
    if request.method == 'POST':
        obj.delete()
    return redirect('test_management')