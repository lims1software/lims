from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.forms.models import model_to_dict
from django.http import JsonResponse
from accounts.decorators import role_required
from ..models import TestType, Test
from ..forms import TestTypeForm, TestForm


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
        form.save()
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
        form.save()
        return JsonResponse({'success': True, 'message': 'Test updated successfully.'})
    return JsonResponse({'success': False, 'errors': form.errors.get_json_data()}, status=400)


@login_required
@role_required('test_edit')
def test_data(request, pk):
    obj = get_object_or_404(Test, pk=pk)
    fields = [f for f in TestForm.Meta.fields if f not in ('operators', 'attachment')]
    data = model_to_dict(obj, fields=fields)
    data['operators'] = list(obj.operators.values_list('id', flat=True))
    data['attachment_name'] = obj.attachment.name.split('/')[-1] if obj.attachment else ''
    return JsonResponse(data)


@login_required
@role_required('test_delete')
def test_delete(request, pk):
    obj = get_object_or_404(Test, pk=pk)
    if request.method == 'POST':
        obj.delete()
    return redirect('test_management')