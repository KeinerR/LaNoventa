from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import Profile, InvitationCode
import uuid


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = 'Perfil'
    fields = ('role', 'avatar_color')


class UserAdmin(BaseUserAdmin):
    inlines = (ProfileInline,)
    list_display = ('email', 'first_name', 'get_role', 'is_active')
    
    @admin.display(description='Rol')
    def get_role(self, obj):
        return obj.profile.get_role_display() if hasattr(obj, 'profile') else '-'


@admin.register(InvitationCode)
class InvitationCodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'created_by', 'used_by', 'is_active', 'created_at')
    list_filter = ('is_active',)
    readonly_fields = ('used_by', 'used_at')
    actions = ['generate_codes']

    @admin.action(description='Generar 5 códigos nuevos')
    def generate_codes(self, request, queryset):
        for _ in range(5):
            InvitationCode.objects.create(
                code=uuid.uuid4().hex[:8].upper(),
                created_by=request.user,
            )
        self.message_user(request, '5 códigos generados exitosamente.')


# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)
