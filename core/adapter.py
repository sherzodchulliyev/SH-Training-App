from allauth.account.adapter import DefaultAccountAdapter

class CleanConsoleAdapter(DefaultAccountAdapter):
    def send_mail(self, template_prefix, email, context):
        # Still send the email so you have it in the terminal
        super().send_mail(template_prefix, email, context)
        
        # ALSO print the clean link separately for easy copy-pasting
        if 'password_reset_url' in context:
            print("\n" + "="*60)
            print("CLEAN PASSWORD RESET LINK (Copy this):")
            print(context['password_reset_url'])
            print("="*60 + "\n")
