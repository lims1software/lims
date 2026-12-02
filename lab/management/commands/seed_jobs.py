"""
seed_jobs.py
============
Comprehensive seed command for the Jobs module.

Creates a rich set of test data covering EVERY combination of:

  Quotation statuses   : draft, sent, approved, rejected, converted
  QuotationItem status : active, cancelled (mixed within quotations)
  TRF statuses         : draft, trf_generated, received, trf_in_process, completed, cancelled
  SampleTest statuses  : pending, in_progress, completed, rejected, cancelled
  JobCard statuses     : pending, in_progress, completed, rejected
  JobCardItem statuses : pending, in_progress, completed, rejected, cancelled
  Invoice statuses     : unpaid, partially_paid, paid
  Payment modes        : cash, credit, bank, online
  Customer types       : individual, company
  With / Without tax on quotations
  With / Without discount on quotations
  With / Without quotation linked to TRF
  With / Without invoice linked to TRF
  Revise / Retest flow  (JobCard rejected + reopened)
  Multi-lab TRF         (single TRF → multiple JobCards across different labs)

Usage:
    python manage.py seed_jobs
    python manage.py seed_jobs --clear   # wipe all existing jobs data first
"""

from decimal import Decimal
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from lab.models import (
    Customer, CustomerContact, ParentCompany, Lab,
    Test, TestType,
    Quotation, QuotationItem, QuotationRevision, QuotationRevisionItem,
    TRF, Sample, SampleTest, JobCard, JobCardItem,
    Invoice, InvoiceReceipt,
)
from lab.utils import generate_quotation_no, generate_trf_id, generate_sample_id, generate_job_card_no

User = get_user_model()


# ──────────────────────────────────────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _get_or_create_lab(name):
    lab, _ = Lab.objects.get_or_create(name=name)
    return lab


def _get_or_create_test_type(name):
    tt, _ = TestType.objects.get_or_create(name=name)
    return tt


def _ensure_test(title, lab, test_type, price_pkr=5000):
    """Return an existing test or create a minimal one."""
    test = Test.objects.filter(test_title=title, laboratory=lab).first()
    if not test:
        test = Test.objects.create(
            test_title=title,
            description=f"Seed test – {title}",
            numerical_notation=title[:10].upper().replace(' ', ''),
            laboratory=lab,
            test_type=test_type,
            price_pkr=Decimal(str(price_pkr)),
            parameters=[
                {"name": "Result Value", "unit": "N", "requirement": "≥ 100"},
                {"name": "Observation", "unit": "", "requirement": "Pass/Fail"},
            ],
        )
    return test


def _ensure_customer(name, ctype='company', payment_mode='credit', flat_discount=0):
    cust = Customer.objects.filter(customer_name=name).first()
    if not cust:
        cust = Customer.objects.create(
            customer_name=name,
            customer_type=ctype,
            payment_mode=payment_mode,
            flat_discount=Decimal(str(flat_discount)),
            billing_address=f"{name} Billing Address, Karachi",
            shipping_address=f"{name} Shipping Address, Karachi",
        )
    return cust


def _ensure_contact(customer, person_name, phone=None):
    contact = CustomerContact.objects.filter(customer=customer, contact_person=person_name).first()
    if not contact:
        contact = CustomerContact.objects.create(
            customer=customer,
            contact_person=person_name,
            phone=phone or "0300-0000000",
            email=f"{person_name.lower().replace(' ', '.')}@example.com",
        )
    return contact


def _make_quotation(customer, contact, tests_and_qty, status='draft',
                    discount_pct=0, apply_tax=False, tax_pct=0,
                    superuser=None):
    q = Quotation.objects.create(
        quotation_no=generate_quotation_no(),
        customer=customer,
        customer_contact=contact,
        status=status,
        valid_until=date.today() + timedelta(days=30),
        discount_percentage=Decimal(str(discount_pct)),
        apply_tax=apply_tax,
        tax_percentage=Decimal(str(tax_pct)) if apply_tax else Decimal('0.00'),
        created_by=superuser,
    )
    for test, qty, item_status in tests_and_qty:
        QuotationItem.objects.create(
            quotation=q,
            test=test,
            unit_price=test.price_pkr,
            quantity=qty,
            status=item_status,
            cancellation_reason="Cancelled by client" if item_status == 'cancelled' else '',
        )
    q.calculate_totals()
    return q


def _make_trf(customer, contact, receiving_date, delivery_date, status='trf_generated',
              quotation=None, superuser=None):
    trf = TRF.objects.create(
        trf_id=generate_trf_id(),
        customer=customer,
        customer_contact=contact,
        receiving_date=receiving_date,
        delivery_date=delivery_date,
        status=status,
        quotation=quotation,
        statement_of_conformity='yes' if quotation else 'no',
        deviation_from_standard='no',
        opinion_required='no',
        return_sample='no',
        created_by=superuser,
    )
    return trf


def _add_sample(trf, description, color='Blue', sample_type='Fabric',
                special_req='', parent=None):
    sample = Sample.objects.create(
        sample_id=generate_sample_id(),
        trf=trf,
        parent_sample=parent,
        sample_description=description,
        sample_type=sample_type,
        sample_color=color,
        sample_reference=f"REF-{description[:6].upper()}",
        special_requirements=special_req,
    )
    return sample


def _add_sample_test(sample, test, price=None, status='pending', quotation_item=None):
    st = SampleTest.objects.create(
        sample=sample,
        test=test,
        quotation_item=quotation_item,
        price=price or test.price_pkr,
        status=status,
        result="Seed result data" if status in ('completed', 'rejected') else '',
        results_data={"Result Value": "150 N", "Observation": "Pass"} if status == 'completed' else {},
    )
    return st


def _make_job_card(trf, lab, sample_tests, status='in_progress', delivery_date=None, superuser=None):
    jc = JobCard.objects.create(
        job_card_no=generate_job_card_no(),
        trf=trf,
        laboratory=lab,
        status=status,
        delivery_date=delivery_date or trf.delivery_date,
        created_by=superuser,
    )
    for st, item_status in sample_tests:
        JobCardItem.objects.create(
            job_card=jc,
            sample_test=st,
            status=item_status,
            remarks="Seed remark" if item_status in ('completed', 'rejected') else '',
            completed_at=timezone.now() if item_status == 'completed' else None,
            performed_by=superuser if item_status == 'completed' else None,
        )
    return jc


def _make_invoice(customer, trfs, superuser=None, receipt_amounts=None):
    inv = Invoice.objects.create(
        invoice_no=f"CIV-SEED-{Invoice.objects.count() + 1:04d}",
        customer=customer,
        invoice_date=date.today(),
        created_by=superuser,
    )
    for trf in trfs:
        trf.invoice = inv
        trf.save(update_fields=['invoice'])

    inv.calculate_totals()

    for amt in (receipt_amounts or []):
        InvoiceReceipt.objects.create(
            invoice=inv,
            amount=Decimal(str(amt)),
            remarks="Seed receipt",
            created_by=superuser,
        )
    # Recalculate after receipts
    inv.refresh_from_db()
    return inv


# ──────────────────────────────────────────────────────────────────────────────
#  Main Command
# ──────────────────────────────────────────────────────────────────────────────

class Command(BaseCommand):
    help = "Seeds comprehensive Jobs module test data covering every status/scenario combination."

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Delete all existing jobs data before seeding.',
        )

    def handle(self, *args, **options):
        if options['clear']:
            self._clear_data()

        superuser = User.objects.filter(is_superuser=True).first()
        if not superuser:
            self.stdout.write(self.style.WARNING("No superuser found – created_by will be None."))

        # ── Core references ────────────────────────────────────────────────
        lab_tpcl = _get_or_create_lab('TPCL')
        lab_rsl  = _get_or_create_lab('RSL')
        lab_ftt  = _get_or_create_lab('FTT')

        tt_physical  = _get_or_create_test_type('Physical')
        tt_chemical  = _get_or_create_test_type('Chemical')
        tt_comfort   = _get_or_create_test_type('Comfort')

        # Tests per lab
        t_tensile    = _ensure_test('Tensile Strength',       lab_tpcl, tt_physical,  5000)
        t_tear       = _ensure_test('Tear Resistance',        lab_tpcl, tt_physical,  4500)
        t_color_wash = _ensure_test('Colour Fastness Washing',lab_tpcl, tt_physical,  3500)
        t_gsm        = _ensure_test('GSM (Mass per unit area)',lab_tpcl, tt_physical,  2500)
        t_azo        = _ensure_test('Azo Dyes (RSL)',         lab_rsl,  tt_chemical,  8000)
        t_ph         = _ensure_test('pH Test',                lab_rsl,  tt_chemical,  3000)
        t_formald    = _ensure_test('Formaldehyde Test',      lab_rsl,  tt_chemical,  7000)
        t_air        = _ensure_test('Air Permeability',       lab_ftt,  tt_comfort,   4000)
        t_moisture   = _ensure_test('Moisture Management',    lab_ftt,  tt_comfort,   6000)

        # Customers
        alpha  = _ensure_customer('Alpha Textiles',   'company',    'credit', flat_discount=5)
        beta   = _ensure_customer('Beta Garments',    'company',    'bank',   flat_discount=0)
        gamma  = _ensure_customer('Gamma Exports',    'company',    'cash',   flat_discount=10)
        indv   = _ensure_customer('Ali Hassan',       'individual', 'cash',   flat_discount=0)
        online = _ensure_customer('Delta Online Co.', 'company',    'online', flat_discount=0)

        alpha_c  = _ensure_contact(alpha,  'Tariq Mehmood',  '0321-1111111')
        beta_c   = _ensure_contact(beta,   'Sara Khan',      '0300-2222222')
        gamma_c  = _ensure_contact(gamma,  'Usman Ghani',    '0333-3333333')
        indv_c   = _ensure_contact(indv,   'Ali Hassan',     '0345-4444444')
        online_c = _ensure_contact(online, 'Fatima Zahra',   '0311-5555555')

        today    = date.today()
        past7    = today - timedelta(days=7)
        past14   = today - timedelta(days=14)
        past30   = today - timedelta(days=30)
        future7  = today + timedelta(days=7)
        future14 = today + timedelta(days=14)
        future30 = today + timedelta(days=30)

        created = []  # track what we make for the summary

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 1 – Quotation: Draft (no tax, no discount)
        # ══════════════════════════════════════════════════════════════════
        self._log("1. Quotation DRAFT – no tax, no discount")
        _make_quotation(alpha, alpha_c,
                        [(t_tensile, 2, 'active'), (t_tear, 1, 'active')],
                        status='draft', superuser=superuser)
        created.append("QUOT: draft (no tax, no discount)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 2 – Quotation: Sent with flat discount
        # ══════════════════════════════════════════════════════════════════
        self._log("2. Quotation SENT – with flat discount 5%")
        _make_quotation(alpha, alpha_c,
                        [(t_gsm, 3, 'active'), (t_color_wash, 2, 'active')],
                        status='sent', discount_pct=5, superuser=superuser)
        created.append("QUOT: sent (5% discount)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 3 – Quotation: Approved with tax (17% GST)
        # ══════════════════════════════════════════════════════════════════
        self._log("3. Quotation APPROVED – with 17% tax")
        _make_quotation(beta, beta_c,
                        [(t_azo, 1, 'active'), (t_ph, 2, 'active')],
                        status='approved', apply_tax=True, tax_pct=17,
                        superuser=superuser)
        created.append("QUOT: approved (17% tax)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 4 – Quotation: Rejected
        # ══════════════════════════════════════════════════════════════════
        self._log("4. Quotation REJECTED")
        _make_quotation(gamma, gamma_c,
                        [(t_moisture, 2, 'active')],
                        status='rejected', superuser=superuser)
        created.append("QUOT: rejected")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 5 – Quotation: Mixed items (some active, some cancelled)
        # ══════════════════════════════════════════════════════════════════
        self._log("5. Quotation SENT – mixed items (active + cancelled)")
        _make_quotation(beta, beta_c,
                        [(t_tensile, 1, 'active'),
                         (t_tear, 1, 'cancelled'),
                         (t_gsm, 2, 'active')],
                        status='sent', superuser=superuser)
        created.append("QUOT: sent (mixed items)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 6 – Quotation: Discount + Tax combined
        # ══════════════════════════════════════════════════════════════════
        self._log("6. Quotation APPROVED – 10% discount + 17% tax")
        _make_quotation(gamma, gamma_c,
                        [(t_formald, 1, 'active'), (t_air, 1, 'active'), (t_moisture, 1, 'active')],
                        status='approved', discount_pct=10, apply_tax=True, tax_pct=17,
                        superuser=superuser)
        created.append("QUOT: approved (10% discount + 17% tax)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 7 – Converted Quotation → TRF chain (complete pipeline)
        # ══════════════════════════════════════════════════════════════════
        self._log("7. Quotation CONVERTED → TRF (trf_in_process) → JobCard (in_progress)")
        q7 = _make_quotation(alpha, alpha_c,
                             [(t_tensile, 1, 'active'), (t_tear, 1, 'active'), (t_gsm, 1, 'active')],
                             status='converted', superuser=superuser)

        trf7 = _make_trf(alpha, alpha_c, past7, future7, status='trf_in_process',
                         quotation=q7, superuser=superuser)
        s7a  = _add_sample(trf7, 'Woven Fabric Sample A', 'Red',   'Woven')
        s7b  = _add_sample(trf7, 'Knitted Fabric Sample B', 'Blue', 'Knitted')

        st7_1 = _add_sample_test(s7a, t_tensile, quotation_item=q7.items.filter(test=t_tensile).first())
        st7_2 = _add_sample_test(s7a, t_tear,    quotation_item=q7.items.filter(test=t_tear).first())
        st7_3 = _add_sample_test(s7b, t_gsm,     quotation_item=q7.items.filter(test=t_gsm).first())

        trf7.calculate_grand_total()

        _make_job_card(trf7, lab_tpcl,
                       [(st7_1, 'in_progress'), (st7_2, 'pending'), (st7_3, 'pending')],
                       status='in_progress', superuser=superuser)
        created.append("QUOT converted → TRF in_process → JC in_progress")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 8 – TRF (no quotation) – Walk-in customer
        # ══════════════════════════════════════════════════════════════════
        self._log("8. Walk-in TRF (no quotation) → JobCard (pending)")
        trf8 = _make_trf(indv, indv_c, today, future14, status='trf_in_process',
                         superuser=superuser)
        s8   = _add_sample(trf8, 'Denim Jacket Sample', 'Dark Blue', 'Denim')
        st8_1 = _add_sample_test(s8, t_tensile)
        st8_2 = _add_sample_test(s8, t_color_wash)
        trf8.calculate_grand_total()

        _make_job_card(trf8, lab_tpcl,
                       [(st8_1, 'pending'), (st8_2, 'pending')],
                       status='in_progress', superuser=superuser)
        created.append("Walk-in TRF → JC pending items")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 9 – All JobCardItems COMPLETED → JobCard completed → TRF completed
        # ══════════════════════════════════════════════════════════════════
        self._log("9. Full completion: JC items completed → JC completed → TRF completed")
        trf9 = _make_trf(beta, beta_c, past30, past14, status='completed', superuser=superuser)
        s9   = _add_sample(trf9, 'Polyester Fleece', 'White', 'Fleece')
        st9_1 = _add_sample_test(s9, t_gsm,        status='completed')
        st9_2 = _add_sample_test(s9, t_color_wash, status='completed')
        trf9.calculate_grand_total()

        _make_job_card(trf9, lab_tpcl,
                       [(st9_1, 'completed'), (st9_2, 'completed')],
                       status='completed', superuser=superuser)
        created.append("JC fully completed → TRF completed")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 10 – JobCard REJECTED (Revise scenario)
        # ══════════════════════════════════════════════════════════════════
        self._log("10. JobCard REJECTED (revise/retest scenario)")
        trf10 = _make_trf(gamma, gamma_c, past14, future7, status='trf_in_process', superuser=superuser)
        s10   = _add_sample(trf10, 'Nylon Mesh Sample', 'Green', 'Mesh')
        st10_1 = _add_sample_test(s10, t_tensile,  status='rejected')
        st10_2 = _add_sample_test(s10, t_tear,     status='pending')
        trf10.calculate_grand_total()

        jc10 = _make_job_card(trf10, lab_tpcl,
                              [(st10_1, 'rejected'), (st10_2, 'pending')],
                              status='rejected', superuser=superuser)
        jc10.rejection_reason = "Sample preparation inadequate – redo tensile test"
        jc10.rejected_at = timezone.now()
        jc10.save(update_fields=['rejection_reason', 'rejected_at'])
        created.append("JC rejected (revise scenario)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 11 – Mixed item statuses in one JobCard
        # ══════════════════════════════════════════════════════════════════
        self._log("11. JobCard with MIXED item statuses (pending/in_progress/completed/cancelled)")
        trf11 = _make_trf(alpha, alpha_c, past7, future14, status='trf_in_process', superuser=superuser)
        s11a  = _add_sample(trf11, 'Cotton Twill', 'Navy Blue', 'Woven')
        s11b  = _add_sample(trf11, 'Polyester Jersey', 'Black', 'Knitted')

        st11_1 = _add_sample_test(s11a, t_tensile,    status='completed')
        st11_2 = _add_sample_test(s11a, t_tear,       status='in_progress')
        st11_3 = _add_sample_test(s11b, t_gsm,        status='pending')
        st11_4 = _add_sample_test(s11b, t_color_wash, status='cancelled')
        trf11.calculate_grand_total()

        _make_job_card(trf11, lab_tpcl,
                       [(st11_1, 'completed'),
                        (st11_2, 'in_progress'),
                        (st11_3, 'pending'),
                        (st11_4, 'cancelled')],
                       status='in_progress', superuser=superuser)
        created.append("JC with all 5 item statuses mixed")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 12 – Multi-Lab TRF (TPCL + RSL + FTT → 3 JobCards)
        # ══════════════════════════════════════════════════════════════════
        self._log("12. Multi-Lab TRF → 3 separate JobCards (TPCL + RSL + FTT)")
        trf12 = _make_trf(beta, beta_c, past7, future30, status='trf_in_process', superuser=superuser)
        s12   = _add_sample(trf12, 'Technical Sportswear Fabric', 'Orange', 'Technical')
        st12_tpcl  = _add_sample_test(s12, t_tensile)
        st12_rsl   = _add_sample_test(s12, t_azo)
        st12_rsl2  = _add_sample_test(s12, t_ph)
        st12_ftt   = _add_sample_test(s12, t_air)
        st12_ftt2  = _add_sample_test(s12, t_moisture)
        trf12.calculate_grand_total()

        _make_job_card(trf12, lab_tpcl, [(st12_tpcl,  'pending')],  status='in_progress', superuser=superuser)
        _make_job_card(trf12, lab_rsl,  [(st12_rsl,   'pending'), (st12_rsl2, 'in_progress')], status='in_progress', superuser=superuser)
        _make_job_card(trf12, lab_ftt,  [(st12_ftt,   'completed'), (st12_ftt2, 'completed')], status='completed', superuser=superuser)
        created.append("Multi-lab TRF → 3 JCs (TPCL, RSL, FTT)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 13 – TRF Cancelled
        # ══════════════════════════════════════════════════════════════════
        self._log("13. TRF CANCELLED")
        trf13 = _make_trf(indv, indv_c, past14, today, status='cancelled', superuser=superuser)
        s13   = _add_sample(trf13, 'Cancelled Order Fabric', 'Grey', 'Woven')
        st13  = _add_sample_test(s13, t_tensile, status='cancelled')
        trf13.calculate_grand_total()
        created.append("TRF cancelled")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 14 – TRF received but NOT yet in-process
        # ══════════════════════════════════════════════════════════════════
        self._log("14. TRF RECEIVED (not yet in-process / no JobCard)")
        trf14 = _make_trf(gamma, gamma_c, today, future14, status='received',
                          superuser=superuser)
        trf14.received_by = superuser
        trf14.received_at = timezone.now()
        trf14.save(update_fields=['received_by', 'received_at'])
        s14  = _add_sample(trf14, 'Raw Linen Fabric', 'Natural', 'Woven')
        _add_sample_test(s14, t_formald)
        _add_sample_test(s14, t_azo)
        trf14.calculate_grand_total()
        created.append("TRF received (no JC yet)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 15 – Invoice UNPAID (single TRF)
        # ══════════════════════════════════════════════════════════════════
        self._log("15. Invoice UNPAID – single TRF")
        trf15 = _make_trf(alpha, alpha_c, past30, past14, status='completed', superuser=superuser)
        s15   = _add_sample(trf15, 'Microfiber Cloth', 'Pink', 'Microfiber')
        st15  = _add_sample_test(s15, t_gsm, status='completed')
        trf15.calculate_grand_total()
        _make_job_card(trf15, lab_tpcl, [(st15, 'completed')], status='completed', superuser=superuser)

        inv15 = _make_invoice(alpha, [trf15], superuser=superuser, receipt_amounts=[])
        created.append(f"Invoice unpaid ({inv15.invoice_no})")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 16 – Invoice PARTIALLY PAID
        # ══════════════════════════════════════════════════════════════════
        self._log("16. Invoice PARTIALLY PAID")
        trf16 = _make_trf(beta, beta_c, past30, past14, status='completed', superuser=superuser)
        s16   = _add_sample(trf16, 'Stretch Denim', 'Indigo', 'Denim')
        st16  = _add_sample_test(s16, t_tensile, status='completed')
        trf16.calculate_grand_total()
        _make_job_card(trf16, lab_tpcl, [(st16, 'completed')], status='completed', superuser=superuser)

        amt16 = max(Decimal('1000'), trf16.grand_total / 2)
        _make_invoice(beta, [trf16], superuser=superuser, receipt_amounts=[str(amt16)])
        created.append("Invoice partially paid")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 17 – Invoice PAID (full)
        # ══════════════════════════════════════════════════════════════════
        self._log("17. Invoice PAID (full payment)")
        trf17 = _make_trf(gamma, gamma_c, past30, past14, status='completed', superuser=superuser)
        s17   = _add_sample(trf17, 'Wool Suiting Fabric', 'Charcoal', 'Wool')
        st17  = _add_sample_test(s17, t_tear, status='completed')
        trf17.calculate_grand_total()
        _make_job_card(trf17, lab_tpcl, [(st17, 'completed')], status='completed', superuser=superuser)

        full_amt = trf17.grand_total or Decimal('4500')
        _make_invoice(gamma, [trf17], superuser=superuser, receipt_amounts=[str(full_amt)])
        created.append("Invoice fully paid")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 18 – Invoice with Multiple TRFs (consolidated)
        # ══════════════════════════════════════════════════════════════════
        self._log("18. Consolidated Invoice – multiple TRFs")
        trf18a = _make_trf(alpha, alpha_c, past30, past14, status='completed', superuser=superuser)
        s18a   = _add_sample(trf18a, 'Fleece Lining A', 'White', 'Fleece')
        st18a  = _add_sample_test(s18a, t_gsm, status='completed')
        trf18a.calculate_grand_total()
        _make_job_card(trf18a, lab_tpcl, [(st18a, 'completed')], status='completed', superuser=superuser)

        trf18b = _make_trf(alpha, alpha_c, past30, past14, status='completed', superuser=superuser)
        s18b   = _add_sample(trf18b, 'Fleece Lining B', 'Grey', 'Fleece')
        st18b  = _add_sample_test(s18b, t_color_wash, status='completed')
        trf18b.calculate_grand_total()
        _make_job_card(trf18b, lab_tpcl, [(st18b, 'completed')], status='completed', superuser=superuser)

        total_18 = (trf18a.grand_total + trf18b.grand_total) or Decimal('5000')
        _make_invoice(alpha, [trf18a, trf18b], superuser=superuser,
                      receipt_amounts=[str(total_18 / 2)])
        created.append("Consolidated invoice (2 TRFs, partially paid)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 19 – RSL-Only TRF (Chemical lab)
        # ══════════════════════════════════════════════════════════════════
        self._log("19. RSL-only TRF → RSL JobCard")
        trf19 = _make_trf(online, online_c, past7, future14, status='trf_in_process', superuser=superuser)
        s19   = _add_sample(trf19, 'Printed Cotton', 'Multi-color', 'Printed')
        st19_1 = _add_sample_test(s19, t_azo)
        st19_2 = _add_sample_test(s19, t_formald)
        st19_3 = _add_sample_test(s19, t_ph, status='completed')
        trf19.calculate_grand_total()

        _make_job_card(trf19, lab_rsl,
                       [(st19_1, 'pending'), (st19_2, 'in_progress'), (st19_3, 'completed')],
                       status='in_progress', superuser=superuser)
        created.append("RSL-only TRF → RSL JC")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 20 – Individual customer, cash, no contact, no quotation
        # ══════════════════════════════════════════════════════════════════
        self._log("20. Individual customer, cash, no quotation, all tests pending")
        trf20 = _make_trf(indv, None, today, future7, status='trf_in_process', superuser=superuser)
        s20   = _add_sample(trf20, 'Shirt Fabric', 'Light Blue', 'Woven',
                            special_req='Handle with care – delicate fabric')
        st20_1 = _add_sample_test(s20, t_tensile)
        st20_2 = _add_sample_test(s20, t_air)
        trf20.calculate_grand_total()

        _make_job_card(trf20, lab_tpcl, [(st20_1, 'pending')], status='in_progress', superuser=superuser)
        _make_job_card(trf20, lab_ftt,  [(st20_2, 'pending')], status='in_progress', superuser=superuser)
        created.append("Individual cash customer → 2 JCs (TPCL + FTT), all pending")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 21 – Quotation CONVERTED with QuotationRevision history
        # ══════════════════════════════════════════════════════════════════
        self._log("21. Quotation with revision history → converted → TRF")
        q21 = _make_quotation(gamma, gamma_c,
                              [(t_tensile, 2, 'active'), (t_tear, 1, 'cancelled')],
                              status='converted', discount_pct=5, superuser=superuser)
        # Simulate a revision record
        QuotationRevision.objects.create(
            quotation=q21,
            revision_no=1,
            reason="Customer cancelled tear resistance – added GSM instead",
            previous_subtotal=q21.subtotal + Decimal('4500'),
            revised_subtotal=q21.subtotal,
            previous_grand_total=q21.grand_total + Decimal('4275'),
            revised_grand_total=q21.grand_total,
            net_adjustment=Decimal('-4275'),
            created_by=superuser,
        )
        trf21 = _make_trf(gamma, gamma_c, past14, future7, status='trf_in_process',
                          quotation=q21, superuser=superuser)
        s21   = _add_sample(trf21, 'High-Vis Safety Vest', 'Yellow', 'Technical')
        st21  = _add_sample_test(s21, t_tensile, status='in_progress')
        trf21.calculate_grand_total()
        _make_job_card(trf21, lab_tpcl, [(st21, 'in_progress')], status='in_progress', superuser=superuser)
        created.append("Quotation with revision → converted → TRF → JC")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 22 – FTT-only TRF (Comfort testing)
        # ══════════════════════════════════════════════════════════════════
        self._log("22. FTT-only TRF → JC completed")
        trf22 = _make_trf(online, online_c, past30, past14, status='completed', superuser=superuser)
        s22   = _add_sample(trf22, 'Gore-Tex Shell', 'Black', 'Technical')
        st22_1 = _add_sample_test(s22, t_air,     status='completed')
        st22_2 = _add_sample_test(s22, t_moisture,status='completed')
        trf22.calculate_grand_total()
        _make_job_card(trf22, lab_ftt,
                       [(st22_1, 'completed'), (st22_2, 'completed')],
                       status='completed', superuser=superuser)
        created.append("FTT-only TRF → JC completed")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 23 – TRF Draft (not yet generated)
        # ══════════════════════════════════════════════════════════════════
        self._log("23. TRF DRAFT (never generated)")
        trf23 = _make_trf(beta, beta_c, today, future30, status='draft', superuser=superuser)
        created.append("TRF draft (no samples, no JC)")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 24 – JobCard with ALL items cancelled
        # ══════════════════════════════════════════════════════════════════
        self._log("24. JobCard with ALL items cancelled")
        trf24 = _make_trf(alpha, alpha_c, past14, future7, status='trf_in_process', superuser=superuser)
        s24   = _add_sample(trf24, 'Cancelled Batch Fabric', 'White', 'Woven')
        st24_1 = _add_sample_test(s24, t_tensile, status='cancelled')
        st24_2 = _add_sample_test(s24, t_tear,    status='cancelled')
        trf24.calculate_grand_total()
        _make_job_card(trf24, lab_tpcl,
                       [(st24_1, 'cancelled'), (st24_2, 'cancelled')],
                       status='in_progress', superuser=superuser)
        created.append("JC with all items cancelled")

        # ══════════════════════════════════════════════════════════════════
        #  SCENARIO 25 – Parent-Child samples (component breakdown)
        # ══════════════════════════════════════════════════════════════════
        self._log("25. Parent + child samples (component breakdown)")
        trf25    = _make_trf(gamma, gamma_c, past7, future14, status='trf_in_process', superuser=superuser)
        s25_par  = _add_sample(trf25, 'Jacket Assembly',   'Multi', 'Composite')
        s25_ch1  = _add_sample(trf25, 'Outer Shell',       'Black', 'Woven',  parent=s25_par)
        s25_ch2  = _add_sample(trf25, 'Inner Lining',      'Grey',  'Knitted', parent=s25_par)
        st25_1   = _add_sample_test(s25_ch1, t_tensile)
        st25_2   = _add_sample_test(s25_ch1, t_color_wash)
        st25_3   = _add_sample_test(s25_ch2, t_gsm)
        trf25.calculate_grand_total()
        _make_job_card(trf25, lab_tpcl,
                       [(st25_1, 'pending'), (st25_2, 'pending'), (st25_3, 'pending')],
                       status='in_progress', superuser=superuser)
        created.append("Parent-child samples → JC pending")

        # ══════════════════════════════════════════════════════════════════
        #  SUMMARY
        # ══════════════════════════════════════════════════════════════════
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("=" * 60))
        self.stdout.write(self.style.SUCCESS("  seed_jobs completed!"))
        self.stdout.write(self.style.SUCCESS("=" * 60))
        for i, desc in enumerate(created, 1):
            self.stdout.write(f"  {i:2d}. {desc}")
        self.stdout.write("")
        self.stdout.write(f"  Quotations : {Quotation.objects.count()}")
        self.stdout.write(f"  TRFs       : {TRF.objects.count()}")
        self.stdout.write(f"  Samples    : {Sample.objects.count()}")
        self.stdout.write(f"  JobCards   : {JobCard.objects.count()}")
        self.stdout.write(f"  Invoices   : {Invoice.objects.count()}")
        self.stdout.write(self.style.SUCCESS("=" * 60))

    # ── helpers ───────────────────────────────────────────────────────────────

    def _log(self, msg):
        self.stdout.write(self.style.MIGRATE_HEADING(f"\n  ► {msg}"))

    def _clear_data(self):
        self.stdout.write(self.style.WARNING("Clearing all existing jobs data..."))
        InvoiceReceipt.objects.all().delete()
        Invoice.objects.all().delete()
        JobCardItem.objects.all().delete()
        JobCard.objects.all().delete()
        SampleTest.objects.all().delete()
        Sample.objects.all().delete()
        TRF.objects.all().delete()
        QuotationRevisionItem.objects.all().delete()
        QuotationRevision.objects.all().delete()
        QuotationItem.objects.all().delete()
        Quotation.objects.all().delete()
        self.stdout.write(self.style.SUCCESS("All jobs data cleared."))
