from django.db import migrations

# Only the shipped templates are fixed: customised ones are duplicates. A fix
# replaces only the wrong part of a value, so a value edited in the console
# stays as it is. Agents compare last_update to download the new template.


def fix_debian_cron_tab_tasks(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="CRON TAB TASKS",
        template__name="Linux Extended (Debian based)",
        template__os="DEB",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        target = section.target
        parts = [
            ('grep -rh --include="*"', 'grep -rH --include="*"'),
            (
                r"import sys,re; l=sys.stdin.read().strip(); f=l.split(); is_sys=len(f)>=6 and not re.match(r'^[\*0-9,\-/]+$',f[5] if len(f)>5 else '');",
                "import sys; p,_,l=sys.stdin.read().strip().partition(':'); f=l.split(); is_sys=not p.startswith('/var/spool/cron/');",
            ),
            (
                "user=f[5] if is_sys and len(f)>5 else '';",
                "user=(f[5] if len(f)>5 else '') if is_sys else p.split('/')[-1];",
            ),
        ]
        if all(old in target for old, new in parts):
            for old, new in parts:
                target = target.replace(old, new)
        target = target.replace(
            "/var/spool/cron/ /var/spool/cron/crontabs/ 2>/dev/null",
            "/var/spool/cron/ 2>/dev/null",
        )
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


def restore_debian_cron_tab_tasks(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="CRON TAB TASKS",
        template__name="Linux Extended (Debian based)",
        template__os="DEB",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        target = section.target
        target = target.replace(
            "/var/spool/cron/ 2>/dev/null",
            "/var/spool/cron/ /var/spool/cron/crontabs/ 2>/dev/null",
        )
        parts = [
            ('grep -rh --include="*"', 'grep -rH --include="*"'),
            (
                r"import sys,re; l=sys.stdin.read().strip(); f=l.split(); is_sys=len(f)>=6 and not re.match(r'^[\*0-9,\-/]+$',f[5] if len(f)>5 else '');",
                "import sys; p,_,l=sys.stdin.read().strip().partition(':'); f=l.split(); is_sys=not p.startswith('/var/spool/cron/');",
            ),
            (
                "user=f[5] if is_sys and len(f)>5 else '';",
                "user=(f[5] if len(f)>5 else '') if is_sys else p.split('/')[-1];",
            ),
        ]
        if all(new in target for old, new in parts):
            for old, new in parts:
                target = target.replace(new, old)
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


def fix_rhel_security_certificate(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="SECURITY CERTIFICATE",
        template__name="Linux Extended (RHEL based)",
        template__os="RHEL",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        target = section.target
        target = target.replace(r"\nAUTORITY=%s\n", r"\nAUTHORITY=%s\n")
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


def restore_rhel_security_certificate(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="SECURITY CERTIFICATE",
        template__name="Linux Extended (RHEL based)",
        template__os="RHEL",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        target = section.target
        target = target.replace(r"\nAUTHORITY=%s\n", r"\nAUTORITY=%s\n")
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


def fix_rhel_cron_tab_tasks(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="CRON TAB TASKS",
        template__name="Linux Extended (RHEL based)",
        template__os="RHEL",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        target = section.target
        target = target.replace(
            r'(find /etc/ /var/spool/ -type f 2>/dev/null | grep -E "cron" | grep -vE "init\.d|systemd|sysconfig|omc|pam\.d") | while read fic;',
            "find /etc/crontab /etc/cron.d/ /var/spool/cron/ -type f 2>/dev/null | while read fic;",
        )
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


def restore_rhel_cron_tab_tasks(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="CRON TAB TASKS",
        template__name="Linux Extended (RHEL based)",
        template__os="RHEL",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        target = section.target
        target = target.replace(
            "find /etc/crontab /etc/cron.d/ /var/spool/cron/ -type f 2>/dev/null | while read fic;",
            r'(find /etc/ /var/spool/ -type f 2>/dev/null | grep -E "cron" | grep -vE "init\.d|systemd|sysconfig|omc|pam\.d") | while read fic;',
        )
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


class Migration(migrations.Migration):
    dependencies = [
        ("section", "0016_software_identity_sections"),
    ]

    operations = [
        migrations.RunPython(fix_debian_cron_tab_tasks, restore_debian_cron_tab_tasks),
        migrations.RunPython(
            fix_rhel_security_certificate, restore_rhel_security_certificate
        ),
        migrations.RunPython(fix_rhel_cron_tab_tasks, restore_rhel_cron_tab_tasks),
    ]
