from django.db import migrations

ANCHOR = "Where-Object { $_.DisplayName -and $_.SystemComponent -ne 1 }"
# registry values with these names make the computed columns fail
EXCLUDE = (
    " | Select-Object -Property * -ExcludeProperty LanguageName, "
    "InstallDateFormatted, InstallPath, ExecutableName, VersionPatch"
)


def update_windows_softwares_target(apps, schema_editor, current, new):
    Template = apps.get_model("template", "Template")
    Section = apps.get_model("section", "Section")

    # customised templates are duplicates, only the shipped ones are patched
    templates = Template.objects.filter(
        name__in=["Windows", "Windows Extended"], os="WIN", is_protected=True
    )

    for template in templates:
        for section in Section.objects.filter(template=template, name="SOFTWARES"):
            if section.target.count(current) != 1:
                raise ValueError(
                    f"Default template command fragment not found once: {current}"
                )
            section.target = section.target.replace(current, new)
            section.save(update_fields=["target"])
        # agents compare last_update to download the new template
        template.save()


def exclude_computed_columns(apps, schema_editor):
    update_windows_softwares_target(apps, schema_editor, ANCHOR, ANCHOR + EXCLUDE)


def restore_computed_columns(apps, schema_editor):
    update_windows_softwares_target(apps, schema_editor, ANCHOR + EXCLUDE, ANCHOR)


class Migration(migrations.Migration):
    dependencies = [
        ("section", "0017_connected_user"),
    ]

    operations = [
        migrations.RunPython(exclude_computed_columns, restore_computed_columns),
    ]
