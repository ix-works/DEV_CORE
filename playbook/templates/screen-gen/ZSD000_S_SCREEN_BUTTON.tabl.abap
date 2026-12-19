@EndUserText.label : 'Ekran ureteci: app-toolbar buton tanimi'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
define structure zsd000_s_screen_button {
  fcode     : gui_func;
  text      : gui_text;
  icon      : icon_d;
  quickinfo : gui_info;
  fkey      : cua_pfno;
}
