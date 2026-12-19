@EndUserText.label : 'Ekran ureteci: dynpro alan tanimi'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
define structure zsd000_s_screen_field {
  cont_type  : scrctype;
  cont_name  : scrcname;
  name       : scrfname;
  type       : scrntype;
  format     : scrftype;
  length     : scrndeflg;
  vislength  : scrnvislg;
  line       : scrnline;
  column     : scrncoln;
  text       : scrfstxg;
  from_dict  : scrfdict;
  input_fld  : scrffein;
  output_fld : scrffout;
  requ_entry : scrffobl;
  poss_entry : scrfcmbprm;
  matchcode  : scrfmtch;
  conv_exit  : scrfucnv;
  ref_field  : scrfwaer;
  group1     : scrfgrp1;
}
