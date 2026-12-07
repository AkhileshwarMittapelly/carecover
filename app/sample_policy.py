"""Generate a FICTIONAL sample health policy PDF so the project runs offline.
Replace with real public policy wordings (insurer websites) for a real demo."""
import sys
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

PAGES = [
 ("1. Policy Overview", [
  "This is the Sample Shield Health Policy issued by Demo Assure General Insurance. It is a fictional document created for software demonstration only.",
  "Sum insured options are Rs 3,00,000, Rs 5,00,000 and Rs 10,00,000 per policy year.",
  "The policy term is one year and can be renewed for life. A grace period of 30 days is allowed after the renewal date to renew without losing continuity benefits.",
  "Adults aged 18 to 65 can be proposed for the first time. Dependent children can be covered from 91 days to 25 years of age.",
  "Free-look period: the policyholder may return the policy within 15 days of receiving it and receive a refund of the premium, after deducting stamp duty and any medical expenses incurred.",
  "Cover applies to treatment taken in India only."]),
 ("2. Definitions", [
  "Hospitalization means admission to a hospital as an in-patient for at least 24 consecutive hours, except for day care procedures.",
  "Pre-existing disease means any condition, ailment or injury diagnosed or treated within 48 months before the first policy start date.",
  "Day care procedure means a treatment that needs less than 24 hours of hospitalization because of technological advances, such as cataract surgery and dialysis.",
  "Network hospital means a hospital that has an agreement with the insurer or its third party administrator (TPA) to provide cashless treatment.",
  "Room rent means the charge for the bed, nursing care and board in a hospital room, and it does not include ICU charges."]),
 ("3. What Is Covered", [
  "3.1 In-patient hospitalization: room rent, nursing, doctor fees, surgeon fees, operation theatre, medicines, diagnostic tests and implants used during hospitalization are covered up to the sum insured.",
  "3.2 Pre-hospitalization: medical expenses incurred for up to 30 days before admission are covered if they relate to the same illness.",
  "3.3 Post-hospitalization: medical expenses incurred for up to 60 days after discharge are covered if they relate to the same illness.",
  "3.4 Day care procedures: more than 150 listed day care procedures are covered, including cataract surgery, dialysis, chemotherapy and radiotherapy.",
  "3.5 Ambulance: road ambulance charges up to Rs 2,000 per hospitalization are covered.",
  "3.6 AYUSH treatment: in-patient treatment under Ayurveda, Yoga, Unani, Siddha and Homeopathy is covered up to the sum insured in a government recognised hospital.",
  "3.7 Organ donor expenses: in-patient hospitalization expenses of the organ donor for a covered transplant are covered up to the sum insured.",
  "3.8 Domiciliary hospitalization: treatment taken at home is covered when the patient cannot be moved to a hospital and the treatment continues for at least 3 consecutive days.",
  "3.9 Mental illness: in-patient treatment for mental illness is covered in the same way as any other illness, as required by the Mental Healthcare Act, 2017."]),
 ("4. Maternity and Newborn Cover", [
  "4.1 Maternity expenses, including normal delivery, caesarean section and lawful medical termination of pregnancy, are covered only after the policy has been in force for 24 months without a break.",
  "4.2 The maternity limit is Rs 50,000 for a normal delivery and Rs 75,000 for a caesarean delivery per policy year.",
  "4.3 Maternity cover is available for a maximum of two deliveries or terminations during the lifetime of the policy.",
  "4.4 The newborn baby is covered from day 1 for up to 30 days within the maternity limit, and vaccination of the newborn is covered up to 90 days.",
  "4.5 Expenses related to surrogate pregnancy are not covered."]),
 ("5. Waiting Periods", [
  "5.1 Initial waiting period: claims arising in the first 30 days of the first policy are not payable, except for claims caused by an accident.",
  "5.2 Pre-existing diseases: expenses related to pre-existing diseases are covered only after 36 months of continuous coverage.",
  "5.3 Specific diseases: a waiting period of 24 months applies to cataract, hernia, hysterectomy, joint replacement unless caused by an accident, kidney stones, tonsillectomy, piles and varicose veins.",
  "5.4 Moratorium: after 60 continuous months of coverage, no claim will be contested on grounds of non-disclosure, except for proven fraud.",
  "5.5 Waiting periods do not apply to emergency treatment after an accident."]),
 ("6. Sub-limits and Co-payment", [
  "6.1 Room rent: the eligible room rent is limited to 1 percent of the sum insured per day, and ICU charges are limited to 2 percent of the sum insured per day.",
  "6.2 If the insured chooses a room costing more than the limit, all other expenses linked to room rent are reduced in the same proportion.",
  "6.3 Cataract surgery is covered up to Rs 40,000 per eye.",
  "6.4 Joint replacement surgery is covered up to Rs 1,50,000 per joint.",
  "6.5 Modern treatments such as robotic surgery and immunotherapy are covered up to 50 percent of the sum insured.",
  "6.6 Co-payment: a co-payment of 10 percent applies to every claim for an insured person aged 61 years or above."]),
 ("7. Exclusions", [
  "7.1 Cosmetic and plastic surgery is not covered, except reconstructive surgery needed because of an accident or cancer.",
  "7.2 Dental treatment is not covered, unless it is needed because of an accident and requires hospitalization.",
  "7.3 Infertility, assisted reproduction and IVF treatment are not covered.",
  "7.4 Obesity and weight-loss surgery is not covered.",
  "7.5 Injury caused by war, self-inflicted injury, and injury from adventure sports are not covered.",
  "7.6 Treatment for alcohol or drug abuse is not covered.",
  "7.7 Out-patient consultations, spectacles, contact lenses and hearing aids are not covered.",
  "7.8 Non-medical items such as gloves, masks and registration charges are not covered.",
  "7.9 Experimental or unproven treatments are not covered.",
  "7.10 Congenital external defects are not covered."]),
 ("8. How to Make a Claim", [
  "8.1 Cashless claims: for planned treatment, inform the TPA at least 48 hours before admission. For emergency treatment, inform the TPA within 24 hours of admission. Treatment must be taken at a network hospital.",
  "8.2 Reimbursement claims: submit the claim form, original bills, discharge summary and investigation reports within 15 days of discharge.",
  "8.3 The insurer will settle or reject a claim within 30 days of receiving the last required document.",
  "8.4 The 24-hour helpline of the TPA is 1800-000-0000 (toll free, fictional number).",
  "8.5 Grievances: write to the insurer's grievance officer. If the complaint is not resolved within 15 days, the policyholder can approach the Insurance Ombudsman."]),
 ("9. Renewal, Bonus and Portability", [
  "9.1 No-claim bonus: the sum insured increases by 10 percent for every claim-free year, up to a maximum of 50 percent.",
  "9.2 Restore benefit: if the sum insured is used up during the year, 100 percent of it is restored once in the policy year for an unrelated illness.",
  "9.3 Health check-up: a free preventive health check-up worth up to Rs 3,000 is available once every two claim-free years.",
  "9.4 Portability: the policyholder can move to another insurer by applying at least 45 days and not more than 60 days before the renewal date.",
  "9.5 Cancellation: the policyholder may cancel at any time and receive a refund on a short-period basis."]),
 ("10. General Conditions", [
  "10.1 The policyholder must disclose all material facts. Fraud or misrepresentation can make the policy void.",
  "10.2 Premium is payable annually, and the premium can be paid in instalments with prior approval of the insurer.",
  "10.3 Change of address, phone number or email must be informed to the insurer in writing.",
  "10.4 This policy is governed by the laws of India."]),
]

def build(path):
    ss = getSampleStyleSheet()
    h = ParagraphStyle("h", parent=ss["Heading2"], spaceAfter=8)
    b = ParagraphStyle("b", parent=ss["Normal"], fontSize=10.5, leading=15, spaceAfter=6)
    doc = SimpleDocTemplate(str(path), pagesize=A4, title="Sample Shield Health Policy (fictional)")
    story = []
    for i, (title, paras) in enumerate(PAGES):
        story.append(Paragraph(title, h))
        story += [Paragraph(p, b) for p in paras]
        if i < len(PAGES) - 1:
            story.append(PageBreak())
    doc.build(story)

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/policies/sample-shield.pdf")
    out.parent.mkdir(parents=True, exist_ok=True)
    build(out)
    print("wrote", out)
