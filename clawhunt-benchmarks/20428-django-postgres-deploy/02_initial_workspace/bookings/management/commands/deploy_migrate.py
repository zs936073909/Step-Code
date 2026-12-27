from django.core.management import BaseCommand, call_command


class Command(BaseCommand):
    help = "执行数据库迁移（初始版本：无分布式锁、无重试）"

    def handle(self, *args, **options):
        call_command("migrate", interactive=False, verbosity=0)
        self.stdout.write("deploy_migrate done")
