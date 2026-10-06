import json
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout
from django.http import JsonResponse, HttpResponse
from .models import CertificationCategory
from .forms import CategoryForm
from .models import Guideline
from .forms import GuidelineForm
from .models import CaseStudy
from .forms import CaseStudyForm
from .models import TimelineStep
from .models import User, SearchLog, Guideline, CertificationCategory, CaseStudy, ComplianceResult, ContentReport, AnalysisLog, Script, ScriptCall, ScriptAction
from .forms import ContentReportForm, AdminReviewForm, UserSignupForm, UnifiedLoginForm, ScriptSubmissionForm, ScriptCallForm
from django.contrib.auth.decorators import user_passes_test

admin_required = user_passes_test(
    lambda u: u.is_authenticated and u.role == 'admin',
    login_url='/admin-login/',
)


# View homepage
def home(request):
    if request.user.is_authenticated and request.user.role in ['producer', 'actor']:
        if request.user.role == 'producer':
            return redirect('producer_dashboard')
        return redirect('actor_dashboard')
    script_calls = ScriptCall.objects.all().order_by('-created_at')
    return render(request, 'pages/home.html', {'script_calls': script_calls})

# Certification categories page
def categories(request):
    if request.user.is_authenticated and request.user.role in ['producer', 'actor']:
        if request.user.role == 'producer':
            return redirect('producer_dashboard')
        return redirect('actor_dashboard')
    categories = CertificationCategory.objects.all()
    return render(request, 'pages/categories.html', {'categories': categories})

# Certification guidelines page
def guidelines(request):
    if request.user.is_authenticated and request.user.role in ['producer', 'actor']:
        if request.user.role == 'producer':
            return redirect('producer_dashboard')
        return redirect('actor_dashboard')
    data = Guideline.objects.all().order_by('category')
    return render(request, 'pages/guidelines.html', {'guidelines': data})


@login_required(login_url='unified_login')
# Selfcheck checklist page
def selfcheck(request):
    return render(request, 'pages/selfcheck.html')


# ---------------------------------------------------------------------------
# COMPLIANCE CHECKLIST  (new feature — POST endpoint)
# ---------------------------------------------------------------------------

# Built-in CBFC guideline rules used as fallback when DB has no entries
_BUILTIN_RULES = [
    {"id": "V1", "category": "Violence", "input_name": "violence", "expected": "low", "label": "No graphic or sustained violence", "certification": "U"},
    {"id": "V2", "category": "Violence", "input_name": "violence", "expected": "medium", "label": "Moderate action scenes present", "certification": "UA"},
    {"id": "V3", "category": "Violence", "input_name": "violence", "expected": "high", "label": "Graphic / explicit violence shown", "certification": "A"},
    {"id": "L1", "category": "Language", "input_name": "language", "expected": "clean", "label": "Clean, inoffensive dialogue throughout", "certification": "U"},
    {"id": "L2", "category": "Language", "input_name": "language", "expected": "mild", "label": "Occasional mild or colloquial language", "certification": "UA"},
    {"id": "L3", "category": "Language", "input_name": "language", "expected": "strong", "label": "Strong / abusive dialogue present", "certification": "A"},
    {"id": "S1", "category": "Substance", "input_name": "substance", "expected": "none", "label": "No alcohol, tobacco or drug references", "certification": "U"},
    {"id": "S2", "category": "Substance", "input_name": "substance", "expected": "moderate", "label": "Substances depicted without glorification", "certification": "UA"},
    {"id": "S3", "category": "Substance", "input_name": "substance", "expected": "explicit", "label": "Explicit glorification of substances shown", "certification": "A"},
]

_CERT_ORDER = {"U": 0, "UA": 1, "A": 2}


# Helper to evaluate CBFC guidelines
def _evaluate_rules(violence, language, substance):
    """Evaluate each rule against user inputs and return passed/violated lists + suggested cert."""
    # Try to use DB Guidelines first, fall back to built-in rules
    db_guidelines = list(Guideline.objects.all())
    if db_guidelines:
        rules = []
        for g in db_guidelines:
            cat_lower = g.category.lower()
            # Map category name to input field
            if "violence" in cat_lower:
                field_val = violence
                condition_met = (
                    (g.certification == "A" and violence == "high") or
                    (g.certification == "UA" and violence == "medium") or
                    (g.certification == "U" and violence == "low")
                )
            elif "language" in cat_lower:
                field_val = language
                condition_met = (
                    (g.certification == "A" and language == "strong") or
                    (g.certification == "UA" and language == "mild") or
                    (g.certification == "U" and language == "clean")
                )
            elif "substance" in cat_lower or "drug" in cat_lower or "alcohol" in cat_lower:
                field_val = substance
                condition_met = (
                    (g.certification == "A" and substance == "explicit") or
                    (g.certification == "UA" and substance == "moderate") or
                    (g.certification == "U" and substance == "none")
                )
            else:
                continue

            rules.append({
                "id": f"GL{g.id}",
                "label": g.title,
                "description": g.description,
                "certification": g.certification,
                "condition_met": condition_met,
            })
    else:
        # Use built-in rules
        rules = []
        for r in _BUILTIN_RULES:
            rules.append({
                "id": r["id"],
                "label": r["label"],
                "description": "",
                "certification": r["certification"],
                "condition_met": {
                    "violence": violence,
                    "language": language,
                    "substance": substance,
                }.get(r["input_name"]) == r["expected"],
            })

    passed = [r for r in rules if r["condition_met"]]
    violated = [r for r in rules if not r["condition_met"]]

    # Suggested category = highest certification triggered by any rule that matches input
    all_relevant = passed  # conditions that are TRUE for the given inputs
    if all_relevant:
        suggested = max(all_relevant, key=lambda r: _CERT_ORDER.get(r["certification"], 0))["certification"]
    else:
        suggested = "U"

    return passed, violated, suggested


@login_required(login_url='unified_login')
# Evaluate compliance checklist & save
def generate_compliance_checklist(request):
    """Receive POST with violence/language/substance, evaluate compliance, save & return JSON."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    violence = request.POST.get("violence", "low")
    language = request.POST.get("language", "clean")
    substance = request.POST.get("substance", "none")

    passed, violated, suggested = _evaluate_rules(violence, language, substance)

    # Persist result
    passed_ids = json.dumps([r["id"] for r in passed])
    violated_ids = json.dumps([r["id"] for r in violated])
    result_obj = ComplianceResult.objects.create(
        violence=violence,
        language=language,
        substance=substance,
        suggested_category=suggested,
        passed_conditions=passed_ids,
        violated_conditions=violated_ids,
    )
    
    # Store analytics data automatically
    AnalysisLog.objects.create(
        violence_level=violence,
        language_level=language,
        substance_level=substance,
        predicted_rating=suggested
    )

    # Case Study Recommendations
    from django.db.models import Q
    recs_data = []
    q_objects = Q()
    reasons = []
    
    if violence in ("medium", "high"):
        q_objects |= Q(incident__icontains="viol") | Q(decision__icontains="viol")
        reasons.append("violence")
    if language in ("mild", "strong"):
        q_objects |= Q(incident__icontains="languag") | Q(incident__icontains="abus") | Q(decision__icontains="abus")
        reasons.append("language")
    if substance in ("moderate", "explicit"):
        q_objects |= Q(incident__icontains="drug") | Q(incident__icontains="alcohol") | Q(incident__icontains="smok")
        reasons.append("substance")
        
    base_qs = CaseStudy.objects.all()
    if q_objects:
        matches = base_qs.filter(q_objects).distinct()
        if not matches.exists():
            matches = base_qs.filter(certification=suggested).distinct()
    else:
        matches = base_qs.filter(certification=suggested).distinct()
        
    for c in matches[:3]:
        reason_str = "Similar " + "/".join(reasons) + " themes" if reasons else f"Matches {suggested} rating profile"
        recs_data.append({
            "title": c.title,
            "category": c.certification,
            "reason": reason_str,
            "description": c.incident
        })

    return JsonResponse({
        "result_id": result_obj.id,
        "suggested_category": suggested,
        "passed": [
            {"id": r["id"], "label": r["label"], "description": r["description"]}
            for r in passed
        ],
        "violated": [
            {"id": r["id"], "label": r["label"], "description": r["description"]}
            for r in violated
        ],
        "recommendations": recs_data,
        "inputs": {
            "violence": violence,
            "language": language,
            "substance": substance,
        },
    })


# Generate PDF compliance report
def compliance_report_pdf(request, result_id):
    """Generate a styled PDF compliance report (ASCII-safe, reportlab)."""
    import io
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    )
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER

    result = get_object_or_404(ComplianceResult, id=result_id)
    passed_ids   = json.loads(result.passed_conditions  or "[]")
    violated_ids = json.loads(result.violated_conditions or "[]")

    gl_map      = {"GL{}".format(g.id): g for g in Guideline.objects.all()}
    builtin_map = {r["id"]: r["label"] for r in _BUILTIN_RULES}

    def get_label(rid):
        return gl_map[rid].title if rid in gl_map else builtin_map.get(rid, rid)

    def get_desc(rid):
        return gl_map[rid].description if rid in gl_map else ""

    DARK_NAVY  = colors.HexColor("#0f172a")
    GREEN      = colors.HexColor("#059669")
    GREEN_BG   = colors.HexColor("#d1fae5")
    RED        = colors.HexColor("#e11d48")
    RED_BG     = colors.HexColor("#ffe4e6")
    SLATE      = colors.HexColor("#64748b")
    LIGHT_GREY = colors.HexColor("#f1f5f9")
    BORDER     = colors.HexColor("#e2e8f0")
    WHITE      = colors.white
    CERT_CLR   = {"U": GREEN, "UA": colors.HexColor("#2563eb"), "A": RED}
    cert_clr   = CERT_CLR.get(result.suggested_category, DARK_NAVY)

    def ps(name, **kw):
        return ParagraphStyle(name, **kw)

    s_title = ps("rl_t",  fontName="Helvetica-Bold",    fontSize=20, textColor=WHITE,
                 alignment=TA_CENTER, spaceAfter=4)
    s_sub   = ps("rl_s",  fontName="Helvetica",          fontSize=11,
                 textColor=colors.HexColor("#cbd5e1"), alignment=TA_CENTER, spaceAfter=2)
    s_meta  = ps("rl_m",  fontName="Helvetica",          fontSize=9,
                 textColor=colors.HexColor("#94a3b8"), alignment=TA_CENTER)
    s_sec   = ps("rl_se", fontName="Helvetica-Bold",    fontSize=12, textColor=DARK_NAVY,
                 spaceBefore=16, spaceAfter=8)
    s_disc  = ps("rl_d",  fontName="Helvetica-Oblique", fontSize=8,  textColor=SLATE,
                 alignment=TA_CENTER, spaceBefore=14)
    s_ival  = ps("rl_iv", fontName="Helvetica-Bold",    fontSize=11, textColor=DARK_NAVY,
                 alignment=TA_CENTER)
    s_ilbl  = ps("rl_il", fontName="Helvetica",          fontSize=8,  textColor=SLATE,
                 alignment=TA_CENTER)
    s_bold  = ps("rl_b",  fontName="Helvetica-Bold",    fontSize=10, textColor=DARK_NAVY,
                 leading=14)
    s_small = ps("rl_sm", fontName="Helvetica",          fontSize=8,  textColor=SLATE, leading=12)
    s_none  = ps("rl_no", fontName="Helvetica-Oblique", fontSize=9,  textColor=SLATE, spaceAfter=2)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm, topMargin=1.5*cm, bottomMargin=2*cm)
    story = []

    # Header banner
    hdr = Table([
        [Paragraph(settings.SITE_NAME.upper(), s_title)],
        [Paragraph("Compliance Checklist Report", s_sub)],
        [Paragraph("Generated: {}  |  Report ID: #{}".format(
            result.created_at.strftime("%d %B %Y, %H:%M"), result.id), s_meta)],
    ], colWidths=[17*cm])
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DARK_NAVY),
        ("TOPPADDING",    (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING",   (0, 0), (-1, -1), 20),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 20),
    ]))
    story += [hdr, Spacer(1, 16)]

    # Input summary
    story.append(Paragraph("User Input Summary", s_sec))
    it = Table([
        [Paragraph("VIOLENCE", s_ilbl), Paragraph("LANGUAGE", s_ilbl), Paragraph("SUBSTANCE", s_ilbl)],
        [Paragraph(result.violence.capitalize(),  s_ival),
         Paragraph(result.language.capitalize(),  s_ival),
         Paragraph(result.substance.capitalize(), s_ival)],
    ], colWidths=[5.6*cm, 5.7*cm, 5.7*cm])
    it.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), LIGHT_GREY),
        ("BOX",          (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEAFTER",    (0, 0), (1, -1),  0.5, BORDER),
        ("TOPPADDING",   (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 10),
        ("ALIGN",        (0, 0), (-1, -1), "CENTER"),
    ]))
    story += [it, Spacer(1, 16)]

    # Certification badge
    story.append(Paragraph("Suggested Certification Category", s_sec))
    ct = Table([[
        Paragraph("Suggested Category", s_ilbl),
        Paragraph(result.suggested_category, ps("rl_cb",
            fontName="Helvetica-Bold", fontSize=30, textColor=WHITE, alignment=TA_CENTER)),
    ]], colWidths=[12*cm, 5*cm])
    ct.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (0, 0), LIGHT_GREY),
        ("BACKGROUND",   (1, 0), (1, 0), cert_clr),
        ("TOPPADDING",   (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 14),
        ("LEFTPADDING",  (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("BOX",          (0, 0), (-1, -1), 0.5, BORDER),
    ]))
    story += [ct, Spacer(1, 20)]

    def cond_rows(id_list, is_pass):
        tag = "PASS" if is_pass else "FAIL"
        bg  = GREEN_BG if is_pass else RED_BG
        bdr = GREEN    if is_pass else RED
        ts  = ps("tag_p" if is_pass else "tag_f",
                 fontName="Helvetica-Bold", fontSize=8, textColor=WHITE, alignment=TA_CENTER)
        rows = []
        for rid in id_list:
            tt = Table([[Paragraph(tag, ts)]], colWidths=[1.4*cm])
            tt.setStyle(TableStyle([
                ("BACKGROUND",   (0, 0), (-1, -1), bdr),
                ("TOPPADDING",   (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING",(0, 0), (-1, -1), 5),
                ("LEFTPADDING",  (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
            ]))
            rid_sty = ps("rid_{}".format(rid), fontName="Helvetica", fontSize=7, textColor=SLATE)
            content = [
                Paragraph(rid, rid_sty),
                Paragraph("<b>{}</b>".format(get_label(rid)), s_bold),
            ]
            d = get_desc(rid)
            if d:
                content.append(Paragraph(d, s_small))
            rt = Table([[tt, content]], colWidths=[1.6*cm, 15.4*cm])
            rt.setStyle(TableStyle([
                ("BACKGROUND",   (0, 0), (-1, -1), bg),
                ("BOX",          (0, 0), (-1, -1), 0.5, bdr),
                ("TOPPADDING",   (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
                ("LEFTPADDING",  (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN",       (0, 0), (-1, -1), "TOP"),
            ]))
            rows += [rt, Spacer(1, 5)]
        return rows

    # Passed
    story.append(Paragraph("Passed Conditions",
        ps("rl_ph", fontName="Helvetica-Bold", fontSize=12,
           textColor=GREEN, spaceBefore=4, spaceAfter=8)))
    if passed_ids:
        story.extend(cond_rows(passed_ids, True))
    else:
        story.append(Paragraph("No conditions explicitly matched.", s_none))
    story.append(Spacer(1, 14))

    # Violated
    story.append(Paragraph("Violated / Not Applicable",
        ps("rl_vh", fontName="Helvetica-Bold", fontSize=12,
           textColor=RED, spaceBefore=4, spaceAfter=8)))
    if violated_ids:
        story.extend(cond_rows(violated_ids, False))
    else:
        story.append(Paragraph("No violations detected.", s_none))

    # Recommendations
    story.append(Spacer(1, 14))
    story.append(Paragraph("Recommended Case Studies",
        ps("rl_rch", fontName="Helvetica-Bold", fontSize=12,
           textColor=colors.HexColor("#d97706"), spaceBefore=4, spaceAfter=8)))
           
    from django.db.models import Q
    q_objects = Q()
    reasons = []
    
    if result.violence in ("medium", "high"):
        q_objects |= Q(incident__icontains="viol") | Q(decision__icontains="viol")
        reasons.append("violence")
    if result.language in ("mild", "strong"):
        q_objects |= Q(incident__icontains="languag") | Q(incident__icontains="abus") | Q(decision__icontains="abus")
        reasons.append("language")
    if result.substance in ("moderate", "explicit"):
        q_objects |= Q(incident__icontains="drug") | Q(incident__icontains="alcohol") | Q(incident__icontains="smok")
        reasons.append("substance")
        
    base_qs = CaseStudy.objects.all()
    if q_objects:
        matches = base_qs.filter(q_objects).distinct()
        if not matches.exists():
            matches = base_qs.filter(certification=result.suggested_category).distinct()
    else:
        matches = base_qs.filter(certification=result.suggested_category).distinct()

    recs = matches[:3]

    if recs:
        for c in recs:
            reason_str = "Similar " + "/".join(reasons) + " themes" if reasons else f"Matches {result.suggested_category} rating profile"
            tt = Table([[Paragraph("CERT: "+c.certification, ps("tag_rc", fontName="Helvetica-Bold", fontSize=7, textColor=WHITE, alignment=TA_CENTER))]], colWidths=[2.2*cm])
            tt.setStyle(TableStyle([
                ("BACKGROUND",   (0, 0), (-1, -1), colors.HexColor("#d97706")),
                ("TOPPADDING",   (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
                ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
            ]))
            content = [
                Paragraph("<b>{}</b>".format(c.title), s_bold),
                Paragraph("<i>{}</i>".format(reason_str), ps("r", fontName="Helvetica-Oblique", fontSize=8, textColor=SLATE)),
                Paragraph(c.incident, s_small)
            ]
            rt = Table([[tt, content]], colWidths=[2.4*cm, 14.6*cm])
            rt.setStyle(TableStyle([
                ("BACKGROUND",   (0, 0), (-1, -1), colors.HexColor("#fffbeb")),
                ("BOX",          (0, 0), (-1, -1), 0.5, colors.HexColor("#fbbf24")),
                ("TOPPADDING",   (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
                ("LEFTPADDING",  (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN",       (0, 0), (-1, -1), "TOP"),
            ]))
            story += [rt, Spacer(1, 5)]
    else:
        story.append(Paragraph("No comparable case studies found.", s_none))


    # Disclaimer
    story += [
        Spacer(1, 14),
        HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceAfter=8),
        Paragraph(
            "NOTE: This report is for educational awareness only and does not constitute "
            "an official CBFC certification decision. Always consult the Central Board of "
            "Film Certification for authoritative guidance.",
            s_disc
        ),
    ]

    doc.build(story)
    buf.seek(0)
    resp = HttpResponse(buf.read(), content_type="application/pdf")
    resp["Content-Disposition"] = 'attachment; filename="compliance_report_{}.pdf"'.format(result.id)
    return resp


# Process timeline steps page
def timeline(request):
    steps = TimelineStep.objects.all()
    return render(request, 'pages/timeline.html', {'steps': steps})


# Past legal case studies page
def casestudies(request):
    if request.user.is_authenticated and request.user.role in ['producer', 'actor']:
        if request.user.role == 'producer':
            return redirect('producer_dashboard')
        return redirect('actor_dashboard')
    cases = CaseStudy.objects.all().order_by('-created_at')
    return render(request, 'pages/casestudies.html', {'cases': cases})

@admin_required
# View logged search query counts
def search_logs(request):
    logs = SearchLog.objects.all().order_by('-count')
    return render(request, 'pages/search_logs.html', {'logs': logs})


# Handle multi-role authentication
def unified_login(request):
    if request.method == "POST":
        form = UnifiedLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            role = form.cleaned_data.get('role')
            if user.role == role:
                login(request, user)
                if role == 'user':
                    return redirect('home')
                elif role == 'producer':
                    return redirect('producer_dashboard')
                elif role == 'actor':
                    return redirect('actor_dashboard')
                elif role == 'admin':
                    return redirect('admin_dashboard')
            else:
                form.add_error('role', 'Invalid role selection for this account.')
    else:
        form = UnifiedLoginForm()
    
    return render(request, 'pages/unified_login.html', {'form': form})

# User registration signup view
def signup_view(request):
    if request.method == 'POST':
        form = UserSignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = UserSignupForm()
    return render(request, 'pages/signup.html', {'form': form})

@user_passes_test(lambda u: u.is_authenticated and u.role == 'user', login_url='/login/')
# Creator submission & messaging dashboard
def user_dashboard(request):
    if request.method == 'POST':
        form = ScriptSubmissionForm(request.POST, request.FILES)
        if form.is_valid():
            script = form.save(commit=False)
            script.uploader = request.user
            script.save()
            return redirect('user_dashboard')
    else:
        form = ScriptSubmissionForm()

    scripts = Script.objects.filter(uploader=request.user).order_by('-created_at')
    count_pending    = scripts.filter(status='pending').count()
    count_interested = scripts.filter(status='interested').count()
    count_accepted   = scripts.filter(status='accepted').count()

    return render(request, 'pages/user_dashboard.html', {
        'form': form,
        'scripts': scripts,
        'count_pending': count_pending,
        'count_interested': count_interested,
        'count_accepted': count_accepted,
    })

@user_passes_test(lambda u: u.is_authenticated and u.role == 'producer', login_url='/login/')
# Producer review & script calls dashboard
def producer_dashboard(request):
    scripts = Script.objects.filter(target_user=request.user).order_by('-created_at')
    
    total_pending = scripts.filter(status='pending').count()
    total_interested = scripts.filter(status='interested').count()
    total_accepted = scripts.filter(status='accepted').count()

    context = {
        'scripts': scripts,
        'total_pending': total_pending,
        'total_interested': total_interested,
        'total_accepted': total_accepted,
        'script_call_form': ScriptCallForm()
    }
    return render(request, 'pages/producer_dashboard.html', context)

@user_passes_test(lambda u: u.is_authenticated and u.role == 'actor', login_url='/login/')
# Actor script review & search dashboard
def actor_dashboard(request):
    scripts = Script.objects.filter(target_user=request.user).order_by('-created_at')
    
    # Handle Genre Filter
    genre_filter = request.GET.get('genre', '')
    if genre_filter:
        scripts = scripts.filter(genre__icontains=genre_filter)

    # Calculate metrics ignoring genre filter
    all_scripts = Script.objects.filter(target_user=request.user)
    total_received = all_scripts.count()
    unread_scripts = all_scripts.filter(is_read=False).count()
    interested_scripts = all_scripts.filter(actor_interest=True).count()
    meetings_scheduled = all_scripts.filter(meeting_requested=True).count()

    genres = Script.objects.filter(target_user=request.user).values_list('genre', flat=True).distinct()

    context = {
        'scripts': scripts,
        'total_received': total_received,
        'unread_scripts': unread_scripts,
        'interested_scripts': interested_scripts,
        'meetings_scheduled': meetings_scheduled,
        'genres': genres,
        'active_genre': genre_filter
    }
    return render(request, 'pages/actor_dashboard.html', context)

@login_required(login_url='/login/')
# Flag screenplay script as read
def mark_script_read(request, script_id):
    if request.method == 'POST' and request.user.role == 'actor':
        script = get_object_or_404(Script, id=script_id, target_user=request.user)
        script.is_read = True
        script.save()
    return redirect('actor_dashboard')

@login_required(login_url='/login/')
# Express interest in script
def mark_interest(request, script_id):
    if request.method == 'POST' and request.user.role == 'actor':
        script = get_object_or_404(Script, id=script_id, target_user=request.user)
        script.actor_interest = True
        script.save()
        
        ScriptAction.objects.create(
            script=script,
            actor_or_producer=request.user,
            action_type='interest',
            message_text="This actor has expressed explicit interest in your project."
        )
    return redirect('actor_dashboard')

@login_required(login_url='/login/')
# Request a narration meeting
def request_meeting(request, script_id):
    if request.method == 'POST' and request.user.role == 'actor':
        script = get_object_or_404(Script, id=script_id, target_user=request.user)
        message_text = request.POST.get('message', '').strip()
        meeting_date_str = request.POST.get('meeting_date')
        
        from datetime import datetime
        from django.utils import timezone
        dt = datetime.fromisoformat(meeting_date_str)
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt)
        m_date = dt.date()
        m_time = dt.time()

        from .models import Meeting
        meeting = Meeting.objects.create(
            script=script,
            actor=request.user,
            creator=script.uploader,
            meeting_date=m_date,
            meeting_time=m_time,
            status='pending'
        )

        script.meeting_requested = True
        script.save()

        # Save date but status remains pending, user must confirm it before it flips script global status
        ScriptAction.objects.create(
            script=script,
            actor_or_producer=request.user,
            meeting=meeting,
            action_type='meeting_request',
            message_text=message_text,
            meeting_date=dt,
            status='pending'
        )
    return redirect('actor_dashboard')

@login_required(login_url='/login/')
# Creator accept/reject meeting request
def respond_meeting(request, action_id, response_type):
    if request.method == 'POST':
        action = get_object_or_404(ScriptAction, id=action_id, action_type='meeting_request')
        # Only the script owner can respond
        if action.script.uploader == request.user:
            meeting = action.meeting
            if response_type == 'accept':
                action.status = 'confirmed'
                action.action_type = 'meeting_confirmed'
                action.save()
                
                # Update script global status
                action.script.status = 'meeting scheduled'
                action.script.save()

                if meeting:
                    meeting.status = 'accepted'
                    meeting.save()
                
            elif response_type == 'reject':
                action.status = 'rejected'
                action.action_type = 'meeting_rejected'
                action.save()

                if meeting:
                    meeting.status = 'rejected'
                    meeting.save()

                # Reset meeting_requested if no other active meeting requests exist
                if not action.script.meetings.filter(status__in=['pending', 'accepted']).exists():
                    action.script.meeting_requested = False
                    action.script.save()
        
    return redirect('user_dashboard')

@login_required(login_url='/login/')
# Creator reply in dashboard messaging
def reply_to_message_user(request, script_id):
    if request.method == 'POST' and request.user.role == 'user':
        script = get_object_or_404(Script, id=script_id, uploader=request.user)
        message_text = request.POST.get('message', '').strip()
        
        if message_text:
            ScriptAction.objects.create(
                script=script,
                actor_or_producer=request.user,
                action_type='message',
                message_text=message_text
            )
    return redirect('user_dashboard')

@login_required(login_url='/login/')
# Actor/Producer script feedback reply
def script_feedback(request, script_id):
    if request.method == 'POST':
        script = get_object_or_404(Script, id=script_id, target_user=request.user)
        message_text = request.POST.get('feedback', '').strip()
        if message_text:
            ScriptAction.objects.create(
                script=script,
                actor_or_producer=request.user,
                message_text=message_text
            )
        if request.user.role == 'producer':
            return redirect('producer_dashboard')
        return redirect('actor_dashboard')
    return redirect('home')

@login_required(login_url='/login/')
# Actor/Producer update script status
def update_script_status(request, script_id, status):
    if request.method == 'POST' and request.user.role in ['producer', 'actor']:
        if status in dict(Script.STATUS_CHOICES).keys():
            script = get_object_or_404(Script, id=script_id, target_user=request.user)
            script.status = status
            script.save()
    if request.user.role == 'producer':
        return redirect('producer_dashboard')
    return redirect('actor_dashboard')

@login_required(login_url='/login/')
# Producer post call for scripts
def create_script_call(request):
    if request.method == 'POST' and request.user.role == 'producer':
        form = ScriptCallForm(request.POST)
        if form.is_valid():
            script_call = form.save(commit=False)
            script_call.producer = request.user
            script_call.save()
    return redirect('producer_dashboard')

@login_required(login_url='/login/')
# Download uploaded script file
def download_script(request, script_id):
    import os
    from django.conf import settings
    from django.http import FileResponse, Http404

    script = get_object_or_404(Script, id=script_id)
    # Check permissions
    if request.user != script.uploader and request.user != script.target_user:
        raise Http404("You do not have permission to download this script.")
        
    if not script.file:
        raise Http404("No file attached to this script.")
        
    file_path = os.path.join(settings.MEDIA_ROOT, script.file.name)
    if os.path.exists(file_path):
        return FileResponse(open(file_path, 'rb'), as_attachment=True, filename=os.path.basename(file_path))
    raise Http404("File not found on server.")

from django.core.exceptions import PermissionDenied

@login_required(login_url='/login/')
# Meetings history list view
def my_meetings(request):
    user = request.user
    from .models import Meeting
    if user.role == 'user':
        # Creator sees only their meetings
        meetings = Meeting.objects.filter(creator=user).order_by('-created_at')
    elif user.role == 'actor':
        # Actor sees only their meetings
        meetings = Meeting.objects.filter(actor=user).order_by('-created_at')
    elif user.role == 'admin':
        # Admin can view all meetings
        meetings = Meeting.objects.all().order_by('-created_at')
    else:
        # Unauthorized users cannot access
        raise PermissionDenied("You do not have permission to view this page.")

    return render(request, 'pages/my_meetings.html', {
        'meetings': meetings,
    })

@login_required(login_url='/login/')
# Creator accept meeting request
def accept_meeting(request, meeting_id):
    if request.method == 'POST':
        from .models import Meeting
        meeting = get_object_or_404(Meeting, id=meeting_id)
        # Check permissions: only Creator can accept
        if request.user == meeting.creator:
            meeting.status = 'accepted'
            meeting.save()

            # Update corresponding ScriptAction (if exists)
            action = meeting.actions.first()
            if action:
                action.status = 'confirmed'
                action.action_type = 'meeting_confirmed'
                action.save()

            # Update Script status
            meeting.script.status = 'meeting scheduled'
            meeting.script.save()
            return redirect('my_meetings')
        else:
            raise PermissionDenied("You do not have permission to accept this meeting.")
    return redirect('my_meetings')

@login_required(login_url='/login/')
# Creator reject meeting request
def reject_meeting(request, meeting_id):
    if request.method == 'POST':
        from .models import Meeting
        meeting = get_object_or_404(Meeting, id=meeting_id)
        # Check permissions: only Creator can reject
        if request.user == meeting.creator:
            meeting.status = 'rejected'
            meeting.save()

            # Update corresponding ScriptAction (if exists)
            action = meeting.actions.first()
            if action:
                action.status = 'rejected'
                action.action_type = 'meeting_rejected'
                action.save()

            # Reset script meeting_requested if no other active meeting requests exist
            if not meeting.script.meetings.filter(status__in=['pending', 'accepted']).exists():
                meeting.script.meeting_requested = False
                meeting.script.save()
                
            return redirect('my_meetings')
        else:
            raise PermissionDenied("You do not have permission to reject this meeting.")
    return redirect('my_meetings')

@login_required(login_url='/login/')
# Actor cancel pending meeting request
def cancel_meeting(request, meeting_id):
    if request.method == 'POST':
        from .models import Meeting
        meeting = get_object_or_404(Meeting, id=meeting_id)
        # Check permissions: only Actor who created can cancel before acceptance
        if request.user == meeting.actor:
            if meeting.status == 'pending':
                script = meeting.script
                # Delete linked ScriptAction first
                action = meeting.actions.first()
                if action:
                    action.delete()
                # Delete Meeting object
                meeting.delete()

                # Reset script meeting_requested if no other active meeting requests exist
                if not script.meetings.filter(status__in=['pending', 'accepted']).exists():
                    script.meeting_requested = False
                    script.save()
                
                return redirect('my_meetings')
            else:
                return HttpResponse("Cannot cancel meeting after acceptance/rejection.", status=400)
        else:
            raise PermissionDenied("You do not have permission to cancel this meeting.")
    return redirect('my_meetings')

@login_required(login_url='/login/')
# Actor edit pending meeting date/time
def edit_meeting(request, meeting_id):
    from .models import Meeting
    meeting = get_object_or_404(Meeting, id=meeting_id)
    # Check permissions: only Actor who created can edit, and only if pending
    if request.user != meeting.actor:
        raise PermissionDenied("You do not have permission to edit this meeting.")
    
    if meeting.status != 'pending':
        return HttpResponse("Cannot edit meeting after acceptance/rejection.", status=400)

    if request.method == 'POST':
        date_str = request.POST.get('meeting_date')
        time_str = request.POST.get('meeting_time')
        
        if date_str and time_str:
            from datetime import date, time, datetime
            meeting.meeting_date = date.fromisoformat(date_str)
            meeting.meeting_time = time.fromisoformat(time_str[:5]) # keep HH:MM format
            meeting.save()

            # Update corresponding ScriptAction if it exists
            action = meeting.actions.first()
            if action:
                from django.utils import timezone
                dt_combined = datetime.combine(meeting.meeting_date, meeting.meeting_time)
                if timezone.is_naive(dt_combined):
                    dt_combined = timezone.make_aware(dt_combined)
                action.meeting_date = dt_combined
                action.save()
                
            return redirect('my_meetings')

    return render(request, 'pages/edit_meeting.html', {
        'meeting': meeting,
    })

# Redirect admin login to unified login
def admin_login(request):
    return redirect('unified_login')

@admin_required
# Admin index system overview
def admin_dashboard(request):
    c_cat = CertificationCategory.objects.count()
    c_gl = Guideline.objects.count()
    c_case = CaseStudy.objects.count()
    c_log = SearchLog.objects.count()
    
    # User Management Metrics
    total_users = User.objects.filter(role='user').count()
    total_producers = User.objects.filter(role='producer').count()
    total_actors = User.objects.filter(role='actor').count()
    total_accounts = User.objects.count()

    return render(request, 'pages/admin_dashboard.html', {
        'count_categories': c_cat,
        'count_guidelines': c_gl,
        'count_cases': c_case,
        'count_search_logs': c_log,
        'total_records': c_cat + c_gl + c_case + c_log,
        'total_users': total_users,
        'total_producers': total_producers,
        'total_actors': total_actors,
        'total_accounts': total_accounts,
    })
# Terminate user session
def logout_view(request):
    logout(request)
    return redirect('admin_login') 

from django.db.models import Q

@admin_required
# Manage registered user accounts
def manage_users(request):
    role_filter = request.GET.get('role', '')
    search_query = request.GET.get('q', '')
    
    users = User.objects.all().order_by('-date_joined')
    if role_filter:
        users = users.filter(role=role_filter)
    if search_query:
        users = users.filter(Q(email__icontains=search_query) | Q(username__icontains=search_query) | Q(first_name__icontains=search_query))
        
    return render(request, 'pages/manage_users.html', {'users': users, 'active_role': role_filter, 'search_query': search_query})

@admin_required
# Admin update user email/password
def update_user_credentials(request, user_id):
    if request.method == 'POST':
        target_user = get_object_or_404(User, id=user_id)
        if target_user.id != request.user.id:
            new_email = request.POST.get('email', '').strip()
            new_password = request.POST.get('password', '').strip()
            
            if new_email:
                target_user.email = new_email
                target_user.username = new_email  # username mapped to email natively
            if new_password:
                target_user.set_password(new_password)
            target_user.save()
    return redirect('manage_users')

@admin_required
# Admin delete user account
def delete_user(request, user_id):
    if request.method == 'POST':
        target_user = get_object_or_404(User, id=user_id)
        if target_user.id != request.user.id:
            target_user.delete()
    return redirect('manage_users')
@admin_required
# View certification categories configuration
def manage_categories(request):
    categories = CertificationCategory.objects.all()
    return render(request, 'pages/manage_categories.html', {'categories': categories})


@admin_required
# Create new certification category
def add_category(request):
    form = CategoryForm(request.POST or None)
    if form.is_valid():
        form.save()
        return redirect('manage_categories')
    return render(request, 'pages/category_form.html', {'form': form})


@admin_required
# Edit existing certification category
def edit_category(request, id):
    category = get_object_or_404(CertificationCategory, id=id)
    form = CategoryForm(request.POST or None, instance=category)
    if form.is_valid():
        form.save()
        return redirect('manage_categories')
    return render(request, 'pages/category_form.html', {'form': form})


@admin_required
# Delete certification category
def delete_category(request, id):
    category = get_object_or_404(CertificationCategory, id=id)
    category.delete()
    return redirect('manage_categories')

@admin_required
# View certification guidelines configuration
def manage_guidelines(request):
    data = Guideline.objects.all()
    return render(request, 'pages/manage_guidelines.html', {'guidelines': data})


@admin_required
# Create new certification guideline
def add_guideline(request):
    form = GuidelineForm(request.POST or None)
    if form.is_valid():
        form.save()
        return redirect('manage_guidelines')
    return render(request, 'pages/guideline_form.html', {'form': form})


@admin_required
# Edit existing certification guideline
def edit_guideline(request, id):
    obj = get_object_or_404(Guideline, id=id)
    form = GuidelineForm(request.POST or None, instance=obj)
    if form.is_valid():
        form.save()
        return redirect('manage_guidelines')
    return render(request, 'pages/guideline_form.html', {'form': form})


@admin_required
# Delete certification guideline
def delete_guideline(request, id):
    obj = get_object_or_404(Guideline, id=id)
    obj.delete()
    return redirect('manage_guidelines')

@admin_required
# View case studies configuration
def manage_case_studies(request):
    cases = CaseStudy.objects.all()
    return render(request, 'pages/manage_case_studies.html', {'cases': cases})


@admin_required
# Create new case study
def add_case(request):
    form = CaseStudyForm(request.POST or None)
    if form.is_valid():
        form.save()
        return redirect('manage_case_studies')
    return render(request, 'pages/case_form.html', {'form': form})


@admin_required
# Edit existing case study
def edit_case(request, id):
    case = get_object_or_404(CaseStudy, id=id)
    form = CaseStudyForm(request.POST or None, instance=case)
    if form.is_valid():
        form.save()
        return redirect('manage_case_studies')
    return render(request, 'pages/case_form.html', {'form': form})


@admin_required
# Delete case study
def delete_case(request, id):
    case = get_object_or_404(CaseStudy, id=id)
    case.delete()
    return redirect('manage_case_studies')


# Search database objects by query
def search(request):
    q = request.GET.get('q')

    if not q:
        return redirect('/')

    # Log search
    log, created = SearchLog.objects.get_or_create(query=q)
    log.count += 1
    log.save()

    guideline = Guideline.objects.filter(title__icontains=q).first()
    category = CertificationCategory.objects.filter(title__icontains=q).first()
    case = CaseStudy.objects.filter(title__icontains=q).first()

    if guideline:
        return redirect('guidelines')

    elif category:
        return redirect('categories')

    elif case:
        return redirect('casestudies')

    return render(request, 'pages/search.html', {
        'query': q,
        'message': 'No results found'
    })


# Creator file guideline violation report
def submit_report(request):
    if request.method == 'POST':
        form = ContentReportForm(request.POST)
        if form.is_valid():
            form.save()
            return render(request, 'pages/report_violation.html', {'success': True, 'form': ContentReportForm()})
    else:
        form = ContentReportForm()
    return render(request, 'pages/report_violation.html', {'form': form})

@admin_required
# View reported guideline violations
def manage_reports(request):
    reports = ContentReport.objects.all().order_by('-created_at')
    return render(request, 'pages/manage_reports.html', {'reports': reports})

@admin_required
# Admin review & resolve reported violation
def review_report(request, id):
    report = get_object_or_404(ContentReport, id=id)
    if request.method == 'POST':
        form = AdminReviewForm(request.POST, instance=report)
        if form.is_valid():
            form.save()
            return redirect('manage_reports')
    else:
        form = AdminReviewForm(instance=report)
    return render(request, 'pages/review_report.html', {'form': form, 'report': report})

@admin_required
# Generate PDF report violation digest
def report_digest_pdf(request):
    import io
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from django.db.models import Count

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
    story = []

    DARK_NAVY = colors.HexColor("#0f172a")
    LIGHT_GREY = colors.HexColor("#f1f5f9")
    BORDER = colors.HexColor("#e2e8f0")

    s_title = ParagraphStyle("rl_t", fontName="Helvetica-Bold", fontSize=20, textColor=DARK_NAVY, alignment=TA_CENTER, spaceAfter=20)
    s_col = ParagraphStyle("rl_c", fontName="Helvetica-Bold", fontSize=11, textColor=colors.white, alignment=TA_CENTER)
    s_row = ParagraphStyle("rl_r", fontName="Helvetica", fontSize=11, textColor=DARK_NAVY, alignment=TA_CENTER)

    story.append(Paragraph(f"{settings.SITE_SHORT_NAME}: Content Violation Reports", s_title))
    
    # Aggregate data
    data = [["Guideline Violated", "Number of Reports"]]
    stats = ContentReport.objects.values('guideline__title').annotate(total=Count('id')).order_by('-total')
    
    for stat in stats:
        title = stat['guideline__title'] or 'Unknown'
        data.append([Paragraph(title, s_row), Paragraph(str(stat['total']), s_row)])

    if len(data) == 1:
        data.append([Paragraph("No reports filed yet", s_row), ""])

    t = Table(data, colWidths=[11*cm, 5*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (1,0), DARK_NAVY),
        ('TEXTCOLOR', (0,0), (1,0), colors.white),
        ('BOX', (0,0), (-1,-1), 0.5, BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(t)

    doc.build(story)
    buf.seek(0)
    resp = HttpResponse(buf.read(), content_type="application/pdf")
    resp["Content-Disposition"] = 'attachment; filename="investigation_digest.pdf"'
    return resp

# Resolved content violations feed
def public_resolved_reports(request):
    """Public view showing only reports the admin has resolved."""
    reports = ContentReport.objects.filter(status='Resolved').order_by('-created_at')
    return render(request, 'pages/resolved_reports.html', {'reports': reports})

@admin_required
# View dashboard analytics logs
def admin_analytics(request):
    from django.db.models import Count
    
    total_analyses = AnalysisLog.objects.count()
    
    # Rating Percentages
    rating_counts = AnalysisLog.objects.values('predicted_rating').annotate(total=Count('predicted_rating'))
    ratings_summary = {"U": 0, "UA": 0, "A": 0, "S": 0}
    for rc in rating_counts:
        rtg = rc['predicted_rating']
        if rtg in ratings_summary:
            ratings_summary[rtg] = rc['total']
    
    pct_u = round((ratings_summary['U'] / total_analyses * 100)) if total_analyses else 0
    pct_ua = round((ratings_summary['UA'] / total_analyses * 100)) if total_analyses else 0
    pct_a = round((ratings_summary['A'] / total_analyses * 100)) if total_analyses else 0
    
    # Find most common high-level factor
    v_high = AnalysisLog.objects.filter(violence_level='high').count()
    l_high = AnalysisLog.objects.filter(language_level='strong').count()
    s_high = AnalysisLog.objects.filter(substance_level='explicit').count()
    
    factors = {"Violence": v_high, "Language": l_high, "Substance Abuse": s_high}
    most_common_factor = max(factors, key=factors.get) if total_analyses > 0 else "None"
    if total_analyses > 0 and factors[most_common_factor] == 0:
        most_common_factor = "No major flags"

    context = {
        'total_analyses': total_analyses,
        'pct_u': pct_u,
        'pct_ua': pct_ua,
        'pct_a': pct_a,
        'most_common_factor': most_common_factor,
        'recent_logs': AnalysisLog.objects.order_by('-created_at')[:10]
    }
    return render(request, 'pages/admin_analytics.html', context)

@admin_required
# Generate PDF analytics report
def analytics_report_pdf(request):
    import io
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from django.utils.timezone import now
    from django.db.models import Count

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm, topMargin=1.5*cm, bottomMargin=2*cm)
    story = []

    s_title = ParagraphStyle("rl_t", fontName="Helvetica-Bold", fontSize=20, textColor=colors.HexColor("#0f172a"), alignment=TA_CENTER)
    s_sub = ParagraphStyle("rl_s", fontName="Helvetica", fontSize=12, textColor=colors.HexColor("#64748b"), alignment=TA_CENTER)
    
    story.append(Paragraph(f"{settings.SITE_SHORT_NAME} Analytics Report", s_title))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"Generated on {now().strftime('%Y-%m-%d %H:%M')}", s_sub))
    story.append(Spacer(1, 20))

    total = AnalysisLog.objects.count()
    rating_counts = AnalysisLog.objects.values('predicted_rating').annotate(t=Count('predicted_rating'))
    dist = {}
    for rc in rating_counts: dist[rc['predicted_rating']] = rc['t']

    data = [
        ["Metric", "Value"],
        ["Total Analyses Run", str(total)],
        ["'U' Rating Predictions", f"{dist.get('U', 0)}"],
        ["'UA' Rating Predictions", f"{dist.get('UA', 0)}"],
        ["'A' Rating Predictions", f"{dist.get('A', 0)}"],
    ]

    t = Table(data, colWidths=[8*cm, 6*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0f172a")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 12),
        ('BACKGROUND', (0,1), (-1,-1), colors.HexColor("#f8fafc")),
        ('GRID', (0,0), (-1,-1), 1, colors.HexColor("#e2e8f0"))
    ]))
    story.append(t)

    doc.build(story)
    buf.seek(0)
    resp = HttpResponse(buf.read(), content_type='application/pdf')
    resp["Content-Disposition"] = 'attachment; filename="analytics_report.pdf"'
    return resp
