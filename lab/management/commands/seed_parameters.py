import csv
import io
from django.core.management.base import BaseCommand
from lab.models import TestParameter

RAW_CSV_DATA = """Category,Test family,Result parameter,Output type,Common unit or scale,Alternative units,Example test method,Reporting notes
Physical,Construction,Fabric mass per unit area (GSM),Numerical,g/m²,oz/yd²; kg/m²,ISO 3801; ASTM D3776/D3776M,State fabric condition and sampling option.
Physical,Construction,Fabric thickness,Numerical,mm,µm; in,ISO 5084; ASTM D1777,Record applied pressure.
Physical,Construction,Fabric width,Numerical,cm,mm; m; in,ASTM D3774,Specify full or usable width.
Physical,Construction,Woven thread density,Numerical,ends/cm; picks/cm,ends/in (EPI); picks/in (PPI),ISO 7211-2; ASTM D3775,Report warp ends and weft picks separately.
Physical,Construction,Weft-knitted stitch density,Numerical,wales/cm; courses/cm,wales/in; courses/in,ASTM D8007,Report wales and courses separately.
Physical,Construction,Yarn linear density,Numerical,tex,dtex; denier; Ne; Nm,ISO 2060; ASTM D1907/D1907M,Ne and Nm are indirect counts. Identify the count system.
Physical,Construction,Yarn twist,Numerical,turns/m,turns/in,ISO 2061; ASTM D1423,Keep twist direction in a separate field.
Physical,Construction,Yarn twist direction,Alphabet / text,None,—,ISO 2061; ASTM D1423,S or Z.
Physical,Construction,Fibre identification,Alphabet / text,None,—,AATCC TM20,"Examples: cotton, polyester, elastane. Allow more than one named fibre."
Physical,Construction,Fibre blend composition,Both,% by mass,g/kg on the same mass basis,ISO 1833 series; AATCC TM20A,Example: Cotton 60% / Polyester 40%. Store a fibre name and mass fraction for each constituent.
Physical,Strength,Tensile maximum force / breaking force,Numerical,N,kN; lbf,ISO 13934-1/-2; ASTM D5034/D5035,"Specify strip or grab method, endpoint and direction."
Physical,Strength,Elongation at maximum force / at break,Numerical,%,—,ISO 13934-1; ASTM D5034/D5035,Identify the endpoint prescribed by the method.
Physical,Strength,Tear force,Numerical,N,cN; lbf; gf,ISO 13937 series; ASTM D1424/D2261,Specify pendulum or constant-rate method and test direction.
Physical,Strength,Bursting strength by diaphragm,Numerical,kPa,MPa; bar; psi,ISO 13938-1/-2; ASTM D3786/D3786M,Record hydraulic or pneumatic method and applicable pressure correction.
Physical,Strength,"Distension at burst, height",Numerical,mm,cm; in,ISO 13938-1/-2,Identify distension as height where applicable.
Physical,Strength,Ball burst force,Numerical,N,kN; lbf,ASTM D3787,Ball burst is a force endpoint.
Physical,Strength,Seam breaking force,Numerical,N,kN; lbf,ISO 13935-1/-2; ASTM D1683/D1683M,"Record strip or grab method, seam type and direction."
Physical,Strength,Seam failure mode,Alphabet / text,None,—,ASTM D1683/D1683M,"Examples: sewing thread break, fabric rupture, seam slippage. Use method terminology."
Physical,Strength,"Seam slippage, opening at specified force",Numerical,mm,cm; in,ISO 13936-2,Record applied force and fabric direction.
Physical,Strength,"Seam slippage, force at specified opening",Numerical,N,kN; lbf,ISO 13936-1,Record specified opening and fabric direction.
Physical,Stretch and recovery,Stretch or extension under specified load,Numerical,%,—,ISO 20932-1; ASTM D3107/D2594,Select method by fabric type. Record load and direction.
Physical,Stretch and recovery,Growth or residual extension after recovery,Numerical,%,—,ISO 20932-1; ASTM D3107/D2594,Record recovery interval and cycle count where relevant.
Physical,Surface durability,"Martindale abrasion, rubs to breakdown",Numerical,rubs,—,ISO 12947-2,Record load and endpoint. Identify any convention used for cycles.
Physical,Surface durability,"Martindale abrasion, mass loss",Numerical,mg,g,ISO 12947-3,Record rub count and load.
Physical,Surface durability,"Pilling, fuzzing or matting appearance",Both,Grade (typically 1–5),—,ISO 12945-1/-2/-3 with ISO 12945-4,Example: 4 or 3–4. Store intermediate grades as ordered scale values.
Physical,Laundering and appearance,Dimensional change after washing and drying,Numerical,%,—,ISO 5077 with ISO 6330; AATCC TM135/TM150,"Use signed values and record the sign convention, directions and wash cycles."
Physical,Laundering and appearance,Skewness or spirality after laundering,Numerical,%,—,ISO 16322 series; AATCC TM179,Select applicable fabric or garment method and record number of cycles.
Physical,Laundering and appearance,Smoothness appearance after laundering,Both,Appearance grade,—,AATCC TM124,Example: SA-3.5. Preserve approved reference-grade labels.
Physical,Laundering and appearance,Crease recovery angle,Numerical,°,—,ISO 2313-1/-2; AATCC TM66,Report direction and recovery interval per method.
Physical,Colour fastness,Washing: colour change,Both,Grey-scale grade 1–5,—,ISO 105-C06; AATCC TM61,Example: 4 or 4–5. Record wash procedure.
Physical,Colour fastness,Washing: staining of adjacent fabric,Both,Grey-scale grade 1–5,—,ISO 105-C06; AATCC TM61,Report by adjacent fibre or fabric as required.
Physical,Colour fastness,Rubbing (crocking): staining,Both,Grey-scale grade or chromatic transference grade,—,ISO 105-X12; AATCC TM8,Report dry and wet results separately. Record the evaluation scale.
Physical,Colour fastness,Perspiration: colour change,Both,Grey-scale grade 1–5,—,ISO 105-E04; AATCC TM15,Report acid and alkaline conditions where the method specifies both.
Physical,Colour fastness,Perspiration: staining,Both,Grey-scale grade 1–5,—,ISO 105-E04; AATCC TM15,Report by adjacent fibre and perspiration condition as applicable.
Physical,Colour fastness,Water: colour change,Both,Grey-scale grade 1–5,—,ISO 105-E01; AATCC TM107,Record colour change separately from staining.
Physical,Colour fastness,Water: staining,Both,Grey-scale grade 1–5,—,ISO 105-E01; AATCC TM107,Report by adjacent fibre or fabric as required.
Physical,Colour fastness,Xenon-arc light: blue wool lightfastness,Both,Blue wool grade 1–8 (European reference set),—,ISO 105-B02,Identify exposure procedure and reference set. Preserve intermediate grades.
Physical,Colour measurement,Instrumental colour difference,Numerical,Dimensionless (ΔE),—,ISO 105-J03; AATCC EP7,"Specify formula, e.g. ΔE CMC(l:c), and instrument settings. Alternate equations yield different metrics."
RSL,General chemistry,pH of aqueous extract,Numerical,Dimensionless (pH),—,ISO 3071,Example: 6.2. Record extraction medium when relevant.
RSL,General chemistry,Extractable formaldehyde,Both,mg/kg,µg/g; ppm (m/m),ISO 14184-1,Report free and hydrolysed formaldehyde by water extraction. Use method-specific reporting limit.
RSL,Restricted dyes,Azo colourants: restricted aromatic amines,Both,mg/kg,µg/g; ppm (m/m),ISO 14362-1/-3,Report individual amines. Identify the separate 4-aminoazobenzene determination where applicable.
RSL,Restricted dyes,Restricted disperse dyes (including allergenic dyes),Both,mg/kg,µg/g; ppm (m/m),DIN 54231,Report individual dyes by name or CAS number where applicable.
RSL,Restricted dyes,Other restricted colourants,Both,mg/kg,µg/g; ppm (m/m),"AFIRM RSL, applicable dye method",Report each named colourant. Confirm method and list by matrix.
RSL,Surfactants,"Alkylphenols (APs), individual and applicable totals",Both,mg/kg,µg/g; ppm (m/m),ISO 21084; AFIRM RSL,Examples: NP and OP. Follow the buyer's total or combined-total rule.
RSL,Surfactants,Alkylphenol ethoxylates (APEOs),Both,mg/kg,µg/g; ppm (m/m),ISO 18254-1; AFIRM RSL,Examples: NPEO and OPEO. Report sums only for specified groupings.
RSL,Metals,Extractable metals,Both,mg/kg of tested material,µg/g; ppm (m/m),EN 16711-2,"Record metal and extraction procedure. Examples: Pb, Cd, Ni, Cr, Co."
RSL,Metals,Total metals,Both,mg/kg of tested material,µg/g; ppm (m/m),EN 16711-1; AFIRM RSL,Record metal and component. Examples: Pb and Cd in prints or trims.
RSL,Metals,Nickel release from metal trims,Both,µg/(cm²·week),—,EN 1811; EN 12472 pretreatment where applicable,Applicable to specified skin-contact hardware. Record surface area and applicable pretreatment.
RSL,Metals,Chromium(VI) in leather trims,Both,mg/kg,µg/g; ppm (m/m),ISO 17075-1/-2,Use the leather-component method and reporting limit.
RSL,"Coatings, prints and trims","Phthalates, individual and specified sum",Both,mg/kg,µg/g; ppm (m/m); % (m/m),ISO 14389; AFIRM RSL,Select the specified component and substances. Use the same basis for sums and conversions.
RSL,"Coatings, prints and trims",Organotin compounds,Both,mg/kg,µg/g; ppm (m/m),ISO 22744-1/-2,Examples: TBT and DBT. Record whether result is expressed as compound or tin per specification.
RSL,"Coatings, prints and trims",Polycyclic aromatic hydrocarbons (PAHs),Both,mg/kg,µg/g; ppm (m/m),"AFIRM RSL, applicable PAH method",Report named PAHs and required sum. Common on applicable rubber/plastic components.
RSL,Finishes and auxiliaries,Chlorophenols,Both,mg/kg,µg/g; ppm (m/m),ISO 17070 for leather; AFIRM RSL for textiles,Examples: PCP and TeCP. Select sample preparation by material.
RSL,Finishes and auxiliaries,Chlorobenzenes and chlorotoluenes,Both,mg/kg,µg/g; ppm (m/m),EN 17137; AFIRM RSL,Report specified individual compounds and required sum.
RSL,Finishes and auxiliaries,Restricted flame retardants,Both,mg/kg,µg/g; ppm (m/m),ISO 17881-1/-2; AFIRM RSL,"Record each target and relevant method, e.g. brominated or organophosphorus."
RSL,Finishes and auxiliaries,Dimethyl fumarate (DMFu),Both,mg/kg,µg/g; ppm (m/m),ISO 16186; AFIRM RSL,Select material-specific method for applicable components or sachets.
RSL,Finishes and auxiliaries,Restricted residual solvents,Both,mg/kg,µg/g; ppm (m/m),"EN 17131-1; AFIRM RSL, by analyte","Examples: DMFa, DMAc and NMP. Verify the method edition, named target and matrix."
RSL,PFAS and fluorine,"Targeted PFAS, individual and specified sums",Both,µg/kg,ng/g; ppb (m/m); mg/kg,"EN 17681 series; AFIRM RSL, by analyte","Select analyte-specific method and reporting basis, e.g. selected PFAAs or FTOHs."
RSL,PFAS and fluorine,Total fluorine (TF) screen,Both,mg F/kg,µg F/g; ppm F (m/m),EN 14582; EN 17813; AFIRM RSL,"Reports elemental fluorine on the stated mass basis, including inorganic and organic contributions."
RSL,PFAS and fluorine,"Total organic fluorine (TOF), where specified",Both,mg F/kg,µg F/g; ppm F (m/m),Scheme- or buyer-specified TOF method,Record preparation and operational definition. Use the applicable TOF endpoint.
RSL,Reporting,"Compliance decision, if requested",Alphabet / text,None,—,Buyer or certification specification,"Pass / Fail / Inconclusive where defined. Record specification, version and decision rule separately."
Comfort,Air and vapour,Air permeability,Numerical,L/(m²·s),mm/s; cm³/(cm²·s); ft³/(ft²·min),ISO 9237; ASTM D737,Record pressure differential and test area.
Comfort,Air and vapour,Water vapour transmission rate (WVTR / MVTR),Numerical,g/(m²·24 h),g/(m²·h); mg/(m²·s),ASTM E96/E96M; AATCC TM204,"Identify procedure, orientation and temperature / relative humidity."
Comfort,Thermal comfort,Thermal resistance (Rct),Numerical,m²·K/W,clo equivalent if requested,ISO 11092,"For the same resistance, 1 clo = 0.155 m²·K/W. Identify fabric hotplate result."
Comfort,Thermal comfort,Water vapour resistance (Ret),Numerical,m²·Pa/W,—,ISO 11092,Record hotplate method and conditions. Ret and WVTR are distinct endpoints.
Comfort,Thermal comfort,Water vapour permeability index (im),Numerical,Dimensionless index,—,ISO 11092,Report calculation from Rct and Ret as prescribed.
Comfort,Thermal comfort,Garment or ensemble insulation,Numerical,clo,m²·K/W,ISO 15831; ASTM F1291,Specify insulation definition and manikin test conditions.
Comfort,Thermal comfort,Instantaneous cool touch (q-max),Numerical,W/cm²,W/m²; kW/m²,JIS L 1927,"Record temperature difference, face and conditioning."
Comfort,Liquid absorption,"Water absorbency, drop wetting time",Numerical,s,min,AATCC TM79,"Record elapsed time. If an upper threshold applies, preserve its comparator."
Comfort,Liquid absorption,Terry fabric surface water absorption,Numerical,%,—,ASTM D4772,Preserve method-specific percent calculation.
Comfort,Wicking,Vertical wicking rate to specified distances,Numerical,mm/s,mm/min; cm/min,AATCC TM197,Record target distance and specimen direction.
Comfort,Wicking,Vertical wicking rate over specified times,Numerical,mm/s,mm/min; cm/min,AATCC TM213,Record measurement interval and specimen direction.
Comfort,Liquid moisture management,"Wetting time, top and bottom",Numerical,s,min,AATCC TM195,Keep separate top and bottom values on the same unit basis.
Comfort,Liquid moisture management,"Absorption rate, top and bottom",Numerical,%/s,%/min,AATCC TM195,Keep separate top and bottom values.
Comfort,Liquid moisture management,"Maximum wetted radius, top and bottom",Numerical,mm,cm,AATCC TM195,Keep separate top and bottom values.
Comfort,Liquid moisture management,"Spreading speed, top and bottom",Numerical,mm/s,mm/min; cm/min,AATCC TM195,Keep separate top and bottom values.
Comfort,Liquid moisture management,Accumulated one-way transport index,Numerical,% (method-defined index),—,AATCC TM195,Keep the negative or positive sign.
Comfort,Liquid moisture management,Overall moisture management capacity (OMMC),Numerical,Dimensionless index (0–1),—,AATCC TM195,Use the raw index. Store any grading scale in its own field.
Comfort,Drying,Drying time,Numerical,min,s; h,"AATCC TM199 or TM201, as applicable",Record procedure and endpoint.
Comfort,Drying,"Drying rate, heated plate",Numerical,mL/h,mL/min; µL/s,AATCC TM201,Use a volume-per-time basis and record the specified water dose.
Comfort,Weather protection,Hydrostatic pressure resistance / head,Numerical,kPa,Pa; mbar; mmH₂O; cmH₂O; psi,ISO 811; AATCC TM127,"Record pressure ramp, test face and endpoint."
Comfort,Weather protection,"Surface wetting, spray rating",Both,Method rating scale,—,ISO 4920; AATCC TM22,Examples: ISO 4 or AATCC 90. Retain method and original rating scale.
Comfort,Weather protection,"Rain penetration, mass gain of blotter",Numerical,g,mg,AATCC TM35,Record rain exposure conditions.
Comfort,Weather protection,"Oil repellency, hydrocarbon resistance",Numerical,AATCC rating 0–8,—,AATCC TM118,Store the grade as an ordinal value.
Comfort,Weather protection,"Ultraviolet protection factor, measured UPF",Numerical,Dimensionless (UPF),—,AATCC TM183,Record dry or wet condition as applicable.
Comfort,Weather protection,"Ultraviolet protection factor, label rating",Both,UPF designation,—,"ASTM D6603; AS/NZS 4399, as applicable",Example: 50+ where allowed. Record the applicable labelling standard.
Comfort,Tactile comfort,"Bending length, cantilever stiffness",Numerical,mm,cm; in,"ASTM D1388, Option A",Report fabric direction.
Comfort,Tactile comfort,"Flexural rigidity, cantilever stiffness",Numerical,µN·m,mN·m; mgf·cm,"ASTM D1388, Option A",Keep flexural rigidity and bending length in separate fields.
Comfort,Tactile comfort,"Fabric hand, descriptive panel assessment",Alphabet / text,None,—,AATCC EP5,"Use approved attributes, e.g. soft, crisp or smooth. Use separate fields for any numerical scale."
"""

class Command(BaseCommand):
    help = "Seeds standard textile testing parameters into TestParameter register."

    def handle(self, *args, **options):
        reader = csv.DictReader(io.StringIO(RAW_CSV_DATA.strip()))
        created_count = 0
        updated_count = 0

        for row in reader:
            cat = row['Category'].strip()
            family = row['Test family'].strip()
            name = row['Result parameter'].strip()
            out_type = row['Output type'].strip()
            unit = row['Common unit or scale'].strip()
            alt_unit = row['Alternative units'].strip()
            method = row['Example test method'].strip()
            notes = row['Reporting notes'].strip()

            if unit.lower() in ('none', '—', '-'):
                unit = ''
            if alt_unit in ('—', '-'):
                alt_unit = ''

            # Map category
            cat_choice = 'Physical'
            if cat.upper() == 'RSL':
                cat_choice = 'RSL'
            elif cat.upper() == 'COMFORT':
                cat_choice = 'Comfort'

            # Map output type
            output_choice = 'Numerical'
            if 'alphabet' in out_type.lower() or 'text' in out_type.lower():
                output_choice = 'Alphabet / text'
            elif 'both' in out_type.lower():
                output_choice = 'Both'

            param, created = TestParameter.objects.update_or_create(
                parameter_name=name,
                defaults={
                    'category': cat_choice,
                    'test_family': family,
                    'output_type': output_choice,
                    'common_unit': unit,
                    'alternative_units': alt_unit,
                    'example_test_method': method,
                    'reporting_notes': notes,
                    'is_active': True,
                }
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(self.style.SUCCESS(
            f"Successfully seeded parameters: {created_count} created, {updated_count} updated (Total: {TestParameter.objects.count()})"
        ))
