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
        parts = [
            ('do user=$(echo "$fic"', 'do owner=$(echo "$fic"'),
            (
                'if [ -n "$user" ]; then minute=',
                'if [ -n "$owner" ]; then user=$owner; minute=',
            ),
        ]
        if all(old in target for old, new in parts):
            for old, new in parts:
                target = target.replace(old, new)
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
        parts = [
            ('do user=$(echo "$fic"', 'do owner=$(echo "$fic"'),
            (
                'if [ -n "$user" ]; then minute=',
                'if [ -n "$owner" ]; then user=$owner; minute=',
            ),
        ]
        if all(new in target for old, new in parts):
            for old, new in parts:
                target = target.replace(new, old)
        target = target.replace(
            "find /etc/crontab /etc/cron.d/ /var/spool/cron/ -type f 2>/dev/null | while read fic;",
            r'(find /etc/ /var/spool/ -type f 2>/dev/null | grep -E "cron" | grep -vE "init\.d|systemd|sysconfig|omc|pam\.d") | while read fic;',
        )
        if target != section.target:
            section.target = target
            section.save()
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
        target = section.target
        target = target.replace(
            "ps aux | tail -n +2 | python3 -c \"import sys,datetime; months={'Jan':'01','Feb':'02','Mar':'03','Apr':'04','May':'05','Jun':'06','Jul':'07','Aug':'08','Sep':'09','Oct':'10','Nov':'11','Dec':'12'}; now=datetime.datetime.now(); [print('USERNAME='+f[0]+' PROCESSID='+f[1]+' CPUUSAGE='+f[2]+' PROCESSMEMORY='+f[3]+' VIRTUALMEMORY='+f[4]+' TTY='+f[6]+' STARTED='+(now.strftime('%Y-')+months.get(f[8][:3],'00')+'-'+f[8][3:]+' '+f[9] if f[8][:3] in months else now.strftime('%Y-%m-%d')+' '+f[8])+' COMMANDLINE='+' '.join(f[10:])) for line in sys.stdin for f in [line.split()] if len(f)>=11]\"",
            "LC_ALL=C ps -eo user=,pid=,pcpu=,pmem=,vsz=,tty=,lstart=,args= | python3 -c \"import sys,datetime; [print('USERNAME='+f[0]+' PROCESSID='+f[1]+' CPUUSAGE='+f[2]+' PROCESSMEMORY='+f[3]+' VIRTUALMEMORY='+f[4]+' TTY='+f[5]+' STARTED='+datetime.datetime.strptime(' '.join(f[7:11]),'%b %d %H:%M:%S %Y').strftime('%Y-%m-%d %H:%M')+' COMMANDLINE='+' '.join(f[11:])) for line in sys.stdin for f in [line.split()] if len(f)>=12]\"",
        )
        if target != section.target:
            section.target = target
            section.save()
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
        target = section.target
        target = target.replace(
            "LC_ALL=C ps -eo user=,pid=,pcpu=,pmem=,vsz=,tty=,lstart=,args= | python3 -c \"import sys,datetime; [print('USERNAME='+f[0]+' PROCESSID='+f[1]+' CPUUSAGE='+f[2]+' PROCESSMEMORY='+f[3]+' VIRTUALMEMORY='+f[4]+' TTY='+f[5]+' STARTED='+datetime.datetime.strptime(' '.join(f[7:11]),'%b %d %H:%M:%S %Y').strftime('%Y-%m-%d %H:%M')+' COMMANDLINE='+' '.join(f[11:])) for line in sys.stdin for f in [line.split()] if len(f)>=12]\"",
            "ps aux | tail -n +2 | python3 -c \"import sys,datetime; months={'Jan':'01','Feb':'02','Mar':'03','Apr':'04','May':'05','Jun':'06','Jul':'07','Aug':'08','Sep':'09','Oct':'10','Nov':'11','Dec':'12'}; now=datetime.datetime.now(); [print('USERNAME='+f[0]+' PROCESSID='+f[1]+' CPUUSAGE='+f[2]+' PROCESSMEMORY='+f[3]+' VIRTUALMEMORY='+f[4]+' TTY='+f[6]+' STARTED='+(now.strftime('%Y-')+months.get(f[8][:3],'00')+'-'+f[8][3:]+' '+f[9] if f[8][:3] in months else now.strftime('%Y-%m-%d')+' '+f[8])+' COMMANDLINE='+' '.join(f[10:])) for line in sys.stdin for f in [line.split()] if len(f)>=11]\"",
        )
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


def fix_rhel_running_process(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="RUNNING PROCESS",
        template__name="Linux Extended (RHEL based)",
        template__os="RHEL",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        target = section.target
        target = target.replace(
            'ps aux 2>/dev/null | tail -n +2 | while read user pid cpu mem vsz rss tty stat started time cmd; do year=$(date +%Y); mon=$(date +%m); day=$(date +%d); if echo "$started" | grep -qE "^[A-Za-z]{3}"; then m=$(echo "$started" | cut -c1-3); d=$(echo "$started" | cut -c4-); m=$(echo "$m" | awk \'BEGIN{split("Jan 01 Feb 02 Mar 03 Apr 04 May 05 Jun 06 Jul 07 Aug 08 Sep 09 Oct 10 Nov 11 Dec 12",a); for(i=1;i<=24;i+=2)m[a[i]]=a[i+1]}{print m[$1]}\'); begin="${year}-${m}-${d} ${time}"; else begin="${year}-${mon}-${day} ${started}"; fi; printf',
            'LC_ALL=C ps -eo user=,pid=,pcpu=,pmem=,vsz=,tty=,lstart=,args= 2>/dev/null | while read user pid cpu mem vsz tty wday month day clock year cmd; do begin=$(date -d "$month $day $year $clock" "+%Y-%m-%d %H:%M"); printf',
        )
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


def restore_rhel_running_process(apps, schema_editor):
    Section = apps.get_model("section", "Section")

    sections = Section.objects.filter(
        name="RUNNING PROCESS",
        template__name="Linux Extended (RHEL based)",
        template__os="RHEL",
        template__is_protected=True,
    ).select_related("template")
    for section in sections:
        target = section.target
        target = target.replace(
            'LC_ALL=C ps -eo user=,pid=,pcpu=,pmem=,vsz=,tty=,lstart=,args= 2>/dev/null | while read user pid cpu mem vsz tty wday month day clock year cmd; do begin=$(date -d "$month $day $year $clock" "+%Y-%m-%d %H:%M"); printf',
            'ps aux 2>/dev/null | tail -n +2 | while read user pid cpu mem vsz rss tty stat started time cmd; do year=$(date +%Y); mon=$(date +%m); day=$(date +%d); if echo "$started" | grep -qE "^[A-Za-z]{3}"; then m=$(echo "$started" | cut -c1-3); d=$(echo "$started" | cut -c4-); m=$(echo "$m" | awk \'BEGIN{split("Jan 01 Feb 02 Mar 03 Apr 04 May 05 Jun 06 Jul 07 Aug 08 Sep 09 Oct 10 Nov 11 Dec 12",a); for(i=1;i<=24;i+=2)m[a[i]]=a[i+1]}{print m[$1]}\'); begin="${year}-${m}-${d} ${time}"; else begin="${year}-${mon}-${day} ${started}"; fi; printf',
        )
        if target != section.target:
            section.target = target
            section.save()
            section.template.save()


class Migration(migrations.Migration):
    dependencies = [
        ("section", "0018_windows_softwares_installpath"),
    ]

    operations = [
        migrations.RunPython(fix_debian_cron_tab_tasks, restore_debian_cron_tab_tasks),
        migrations.RunPython(
            fix_rhel_security_certificate, restore_rhel_security_certificate
        ),
        migrations.RunPython(fix_rhel_cron_tab_tasks, restore_rhel_cron_tab_tasks),
        migrations.RunPython(
            fix_debian_running_process, restore_debian_running_process
        ),
        migrations.RunPython(fix_rhel_running_process, restore_rhel_running_process),
    ]
