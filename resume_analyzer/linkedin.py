"""LinkedIn profile drafts built only from what was found in the resume."""

from .skills_db import display_name

SOFT = {"communication", "leadership", "problem solving", "teamwork", "agile"}
CHECKLIST = [
    "Use a clear, friendly profile photo (face visible, plain background).",
    "Set a custom profile URL: linkedin.com/in/yourname.",
    "Write a headline with your skills, not just 'Student'.",
    "Add your best 2-3 projects in the Featured section with links.",
    "Add certifications under 'Licenses & certifications'.",
    "Pin your top 5 skills and ask classmates for endorsements.",
    "Turn on 'Open to work' for internships (recruiters only, if you prefer).",
    "Post about one project or hackathon result - recruiters notice activity.",
]


def linkedin_suggestions(parsed):
    """Return headline ideas, an About draft, skills to pin and hashtags."""
    skills = [s for s in parsed.get("skills", []) if s not in SOFT]
    top = [display_name(s) for s in skills[:5]]
    joined = " | ".join(top[:3]) or "[Your top skills]"
    listed = ", ".join(top) or "[your skills]"
    return {
        "headlines": [
            (
                f"[Your degree] Student at [College] | {joined} | Open to"
                " internships"
            ),
            f"{joined} | Building practical projects | [Your interest area]",
            (
                f"Aspiring [Role] | {', '.join(top[:4]) or '[skills]'} |"
                " Hackathon participant"
            ),
        ],
        "about": (
            "I'm a [degree] student at [college] who enjoys building"
            f" practical projects with {listed}.\n\nRecently I worked on"
            " [project name], where I [what you built and the result, with a"
            " number].\n\nI'm looking for [internship / entry-level role] in"
            " [field]. Happy to connect and learn!"
        ),
        "skills": top,
        "hashtags": [
            f"#{s.replace(' ', '').replace('.', '')}" for s in top[:5]
        ],
        "checklist": CHECKLIST,
    }
