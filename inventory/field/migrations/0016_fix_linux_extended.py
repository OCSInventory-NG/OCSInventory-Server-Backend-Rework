from django.db import migrations

# Only the shipped templates are fixed: customised ones are duplicates. A fix
# replaces only the wrong part of a value, so a value edited in the console
# stays as it is. Agents compare last_update to download the new template.


def fix_debian_uptime(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="UPTIME",
        template__name="Linux Extended (Debian based)",
        template__os="DEB",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        if section.fields.filter(
            name="LOG DATE", retrieval_value="LOG DATE=(.+)"
        ).update(retrieval_value="LOG_DATE=(.+)"):
            section.template.save()


def restore_debian_uptime(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="UPTIME",
        template__name="Linux Extended (Debian based)",
        template__os="DEB",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        if section.fields.filter(
            name="LOG DATE", retrieval_value="LOG_DATE=(.+)"
        ).update(retrieval_value="LOG DATE=(.+)"):
            section.template.save()


def fix_debian_running_process(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="RUNNING PROCESS",
        template__name="Linux Extended (Debian based)",
        template__os="DEB",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        if section.fields.filter(
            name="PROCESS MEMORY", retrieval_value="PROCESSMEMORY=(.+)"
        ).update(retrieval_value=r"PROCESSMEMORY=(\S+)"):
            section.template.save()

        if section.fields.filter(name="TTY", retrieval_value=r"TTY=(\S)").update(
            retrieval_value=r"TTY=(\S+)"
        ):
            section.template.save()


def restore_debian_running_process(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="RUNNING PROCESS",
        template__name="Linux Extended (Debian based)",
        template__os="DEB",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        if section.fields.filter(name="TTY", retrieval_value=r"TTY=(\S+)").update(
            retrieval_value=r"TTY=(\S)"
        ):
            section.template.save()

        if section.fields.filter(
            name="PROCESS MEMORY", retrieval_value=r"PROCESSMEMORY=(\S+)"
        ).update(retrieval_value="PROCESSMEMORY=(.+)"):
            section.template.save()


def fix_debian_firewall_rules(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="FIREWALL RULES",
        template__name="Linux Extended (Debian based)",
        template__os="DEB",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        if section.fields.filter(
            name="COMMENT", retrieval_value=r"COMMENT=(\S+)"
        ).update(retrieval_value="COMMENT=(.*?) OTHER="):
            section.template.save()


def restore_debian_firewall_rules(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="FIREWALL RULES",
        template__name="Linux Extended (Debian based)",
        template__os="DEB",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        if section.fields.filter(
            name="COMMENT", retrieval_value="COMMENT=(.*?) OTHER="
        ).update(retrieval_value=r"COMMENT=(\S+)"):
            section.template.save()


class Migration(migrations.Migration):
    dependencies = [
        ("field", "0015_software_identity_fields"),
    ]

    operations = [
        migrations.RunPython(fix_debian_uptime, restore_debian_uptime),
        migrations.RunPython(
            fix_debian_running_process, restore_debian_running_process
        ),
        migrations.RunPython(fix_debian_firewall_rules, restore_debian_firewall_rules),
    ]
