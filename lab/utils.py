import re
from datetime import datetime
from django.utils import timezone
from .models import TRF, Sample, JobCard, JobCardItem, Quotation, SampleTest, Invoice


def get_current_mmyy():
    now = datetime.now()
    return f"{now.strftime('%m')}{now.strftime('%y')}"


def generate_invoice_no():
    mmyy = get_current_mmyy()
    prefix = f"CIV-{mmyy}-"
    latest = Invoice.objects.filter(invoice_no__startswith=prefix).order_by('-id').first()
    if latest:
        match = re.search(r'CIV-\d+-(\d+)', latest.invoice_no)
        if match:
            next_num = int(match.group(1)) + 1
            return f"{prefix}{next_num:04d}"
    return f"{prefix}1001"


def generate_trf_id():
    mmyy = get_current_mmyy()
    prefix = f"JID-{mmyy}-"
    latest = TRF.objects.filter(trf_id__startswith=prefix).order_by('-id').first()
    if latest:
        match = re.search(r'JID-\d+-(\d+)', latest.trf_id)
        if match:
            next_num = int(match.group(1)) + 1
            return f"{prefix}{next_num}"
    return f"{prefix}1001"


def generate_sample_id():
    mmyy = get_current_mmyy()
    prefix = f"SID/{mmyy}/"
    latest = Sample.objects.filter(sample_id__startswith=prefix).order_by('-id').first()
    if latest:
        match = re.search(r'SID/\d+/(\d+)', latest.sample_id)
        if match:
            next_num = int(match.group(1)) + 1
            return f"{prefix}{next_num:06d}"
    return f"{prefix}000001"


def generate_job_card_no():
    mmyy = get_current_mmyy()
    prefix = f"JC-{mmyy}-"
    latest = JobCard.objects.filter(job_card_no__startswith=prefix).order_by('-id').first()
    if latest:
        match = re.search(r'JC-\d+-(\d+)', latest.job_card_no)
        if match:
            next_num = int(match.group(1)) + 1
            return f"{prefix}{next_num:05d}"
    return f"{prefix}10001"


def generate_quotation_no():
    mmyy = get_current_mmyy()
    prefix = f"QT-{mmyy}-"
    latest = Quotation.objects.filter(quotation_no__startswith=prefix).order_by('-id').first()
    if latest:
        match = re.search(r'QT-\d+-(\d+)', latest.quotation_no)
        if match:
            next_num = int(match.group(1)) + 1
            return f"{prefix}{next_num:04d}"
    return f"{prefix}0001"


def generate_job_cards_for_trf(trf, user=None):
    """
    Groups tests by Laboratory and creates a JobCard per Laboratory.
    Also marks the TRF as received (with received_by/received_at) even if
    no tests exist yet.
    """
    sample_tests = SampleTest.objects.filter(sample__trf=trf).select_related('test__laboratory', 'sample')

    if user and not trf.received_by:
        trf.received_by = user
    if not trf.received_at:
        trf.received_at = timezone.now()

    if not sample_tests.exists():
        if trf.status in ('draft', 'trf_generated'):
            trf.status = 'received'
        trf.save()
        return []

    labs = {}
    for st in sample_tests:
        lab = st.test.laboratory
        if lab not in labs:
            labs[lab] = []
        labs[lab].append(st)

    created_cards = []
    for lab, tests in labs.items():
        job_card, created = JobCard.objects.get_or_create(
            trf=trf,
            laboratory=lab,
            defaults={
                'job_card_no': generate_job_card_no(),
                'status': 'in_progress',
                'delivery_date': trf.delivery_date,
                'created_by': user,
            }
        )
        if created:
            created_cards.append(job_card)

        for st in tests:
            JobCardItem.objects.get_or_create(
                job_card=job_card,
                sample_test=st,
                defaults={'status': 'pending'}
            )

    trf.status = 'trf_in_process'
    trf.save()

    return created_cards
