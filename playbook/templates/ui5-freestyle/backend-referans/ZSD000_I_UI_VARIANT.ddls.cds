@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'UI Kolon Varyant'
@Metadata.allowExtensions: true
define root view entity ZSD000_I_UI_VARIANT
  as select from zsd000_t_uivar
{
  key variant_uuid as VariantUuid,
      username      as Username,
      report        as ReportId,
      variant_name  as VariantName,
      is_default    as IsDefault,
      config        as Config,
      created_by    as CreatedBy,
      created_at    as CreatedAt,
      // ETag alanı: framework doldurur (@Semantics.systemDateTime.lastChangedAt; setAdmin yazmaz).
      @Semantics.systemDateTime.lastChangedAt: true
      changed_at    as ChangedAt,
      is_shared     as IsShared,
      changed_by    as ChangedBy,
      // Yalnız gösterim (UI oturum kullanıcısını bilmez); kurallar sınıfta.
      cast( case when username = $session.user then 'X' else ' ' end as xfeld ) as IsOwner
}
// Kendi varyantları + herkesin genel ('X') varyantları.
where username  = $session.user
   or is_shared = 'X'
