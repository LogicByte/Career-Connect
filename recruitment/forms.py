from django import forms
from django.utils import timezone

from .models import Company, CompanyMembership, Job, JobApplication, Resume

MAX_RESUME_SIZE = 5 * 1024 * 1024


def validate_resume_file(uploaded_file):
    if uploaded_file.size > MAX_RESUME_SIZE:
        raise forms.ValidationError("CV files must be 5 MB or smaller.")
    if not uploaded_file.name.lower().endswith(".pdf"):
        raise forms.ValidationError("Upload a PDF file.")

    header = uploaded_file.read(1024)
    uploaded_file.seek(0)
    if b"%PDF-" not in header:
        raise forms.ValidationError("The uploaded file is not a valid PDF.")

    return uploaded_file


class CompanyCreationForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ("name",)
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "autocomplete": "organization",
                    "placeholder": "Company name",
                }
            ),
        }


class JobForm(forms.ModelForm):
    status = forms.ChoiceField(
        choices=(
            (Job.Status.DRAFT, Job.Status.DRAFT.label),
            (Job.Status.OPEN, Job.Status.OPEN.label),
            (Job.Status.CLOSED, Job.Status.CLOSED.label),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Job
        fields = ("title", "description", "location", "deadline", "status")
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 8}
            ),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "deadline": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["deadline"].input_formats = ["%Y-%m-%dT%H:%M"]

    def clean(self):
        cleaned_data = super().clean()
        deadline = cleaned_data.get("deadline")
        status = cleaned_data.get("status")
        if (
            deadline is not None
            and status == Job.Status.OPEN
            and deadline <= timezone.now()
        ):
            self.add_error(
                "deadline",
                "An open job must have a future application deadline.",
            )
        return cleaned_data


class CompanyMembershipRoleForm(forms.Form):
    role = forms.ChoiceField(
        choices=CompanyMembership.Role.choices,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )


class ApplicationStatusForm(forms.Form):
    status = forms.ChoiceField(
        choices=(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, choices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = [("", "Choose a status"), *choices]


class ApplicationForm(forms.ModelForm):
    applicant_first_name = forms.CharField(
        label="First name",
        max_length=150,
        widget=forms.TextInput(
            attrs={"class": "form-control", "autocomplete": "given-name"}
        ),
    )
    applicant_last_name = forms.CharField(
        label="Last name",
        max_length=150,
        widget=forms.TextInput(
            attrs={"class": "form-control", "autocomplete": "family-name"}
        ),
    )
    applicant_email = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(
            attrs={"class": "form-control", "autocomplete": "email"}
        ),
    )
    resume_file = forms.FileField(
        label="Upload a CV",
        required=False,
        validators=(validate_resume_file,),
        widget=forms.ClearableFileInput(
            attrs={"class": "form-control", "accept": ".pdf,application/pdf"}
        ),
    )

    class Meta:
        model = JobApplication
        fields = (
            "resume",
            "applicant_first_name",
            "applicant_last_name",
            "applicant_email",
            "cover_letter",
        )
        widgets = {
            "resume": forms.Select(attrs={"class": "form-select"}),
            "cover_letter": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 7,
                    "maxlength": 5000,
                    "placeholder": "Tell the hiring team why this role is a good fit.",
                }
            ),
        }

    def __init__(self, applicant, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["resume"].queryset = Resume.objects.filter(
            owner=applicant
        ).order_by("-is_default", "label")
        self.fields["resume"].required = False
        self.fields["resume"].empty_label = "Choose a saved CV"
        self.fields["applicant_first_name"].initial = applicant.first_name
        self.fields["applicant_last_name"].initial = applicant.last_name
        self.fields["applicant_email"].initial = applicant.email

    def clean(self):
        cleaned_data = super().clean()
        resume = cleaned_data.get("resume")
        uploaded_file = cleaned_data.get("resume_file")
        if resume and uploaded_file:
            self.add_error(
                "resume_file",
                "Choose a saved CV or upload one, not both.",
            )
        elif (
            not resume
            and not uploaded_file
            and not self.files.get("resume_file")
        ):
            self.add_error(
                "resume",
                "Choose a saved CV or upload a CV to continue.",
            )
        return cleaned_data


class ResumeUploadForm(forms.Form):
    label = forms.CharField(
        label="CV label",
        max_length=120,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "e.g. Software Engineer CV",
            }
        ),
    )
    file = forms.FileField(
        label="CV file",
        validators=(validate_resume_file,),
        widget=forms.ClearableFileInput(
            attrs={"class": "form-control", "accept": ".pdf,application/pdf"}
        ),
    )
