CLASS lhc_variant DEFINITION INHERITING FROM cl_abap_behavior_handler.
  PRIVATE SECTION.
    " Idempotent guard (LUW-scope): setAdmin'in IN LOCAL MODE MODIFY'i on-save
    " det'i yeniden tetikler; 2. pas anahtari burada -> CONTINUE -> dongu kirilir.
    DATA mt_done TYPE SORTED TABLE OF sysuuid_x16 WITH UNIQUE KEY table_line.

    TYPES: BEGIN OF ty_uuid,
             variant_uuid TYPE zsd000_t_uivar-variant_uuid,
           END OF ty_uuid,
           tt_uuid TYPE STANDARD TABLE OF ty_uuid WITH EMPTY KEY,
           BEGIN OF ty_report,
             report TYPE zsd000_t_uivar-report,
           END OF ty_report,
           tt_report TYPE STANDARD TABLE OF ty_report WITH EMPTY KEY,
           BEGIN OF ty_db,
             variant_uuid TYPE zsd000_t_uivar-variant_uuid,
             username     TYPE zsd000_t_uivar-username,
             report       TYPE zsd000_t_uivar-report,
             variant_name TYPE zsd000_t_uivar-variant_name,
             is_default   TYPE zsd000_t_uivar-is_default,
             is_shared    TYPE zsd000_t_uivar-is_shared,
           END OF ty_db,
           tt_db TYPE STANDARD TABLE OF ty_db WITH EMPTY KEY.

    METHODS get_global_authorizations FOR GLOBAL AUTHORIZATION
      IMPORTING REQUEST requested_authorizations FOR variant RESULT result.
    METHODS setadmin FOR DETERMINE ON SAVE
      IMPORTING keys FOR variant~setadmin.
    METHODS valownerchange FOR VALIDATE ON SAVE
      IMPORTING keys FOR variant~valownerchange.
    METHODS valownerdelete FOR VALIDATE ON SAVE
      IMPORTING keys FOR variant~valownerdelete.
    METHODS valnameunique FOR VALIDATE ON SAVE
      IMPORTING keys FOR variant~valnameunique.
    METHODS norm_name
      IMPORTING iv_name        TYPE csequence
      RETURNING VALUE(rv_name) TYPE string.
ENDCLASS.

CLASS lhc_variant IMPLEMENTATION.

  METHOD get_global_authorizations.
  ENDMETHOD.

  " Create (CreatedBy bos) -> Username + audit doldur; sonraki update -> ChangedBy.
  " ChangedAt (ETag) framework'te (@Semantics.systemDateTime.lastChangedAt) -> burada yazilmaz.
  METHOD setadmin.
    READ ENTITIES OF zsd000_i_ui_variant IN LOCAL MODE
      ENTITY variant FIELDS ( createdby ) WITH CORRESPONDING #( keys )
      RESULT DATA(lt).
    GET TIME STAMP FIELD DATA(lv_now).
    DATA lt_upd TYPE TABLE FOR UPDATE zsd000_i_ui_variant.
    LOOP AT lt INTO DATA(ls).
      IF line_exists( mt_done[ table_line = ls-variantuuid ] ).
        CONTINUE.
      ENDIF.
      INSERT ls-variantuuid INTO TABLE mt_done.
      IF ls-createdby IS INITIAL.
        APPEND VALUE #( %tky = ls-%tky
          username  = sy-uname
          createdby = sy-uname
          createdat = lv_now
          changedby = sy-uname
          %control-username  = if_abap_behv=>mk-on
          %control-createdby = if_abap_behv=>mk-on
          %control-createdat = if_abap_behv=>mk-on
          %control-changedby = if_abap_behv=>mk-on ) TO lt_upd.
      ELSE.
        APPEND VALUE #( %tky = ls-%tky
          changedby = sy-uname
          %control-changedby = if_abap_behv=>mk-on ) TO lt_upd.
      ENDIF.
    ENDLOOP.
    IF lt_upd IS NOT INITIAL.
      MODIFY ENTITIES OF zsd000_i_ui_variant IN LOCAL MODE
        ENTITY variant UPDATE FROM lt_upd
        REPORTED DATA(lr).
    ENDIF.
  ENDMETHOD.

  " Kaydeden disindaki kullanici genel varyantta yalniz Config'i degistirir,
  " ozel varyanta hic dokunamaz. Eski deger DB'den, yeni deger tampondan (deger bazli).
  METHOD valownerchange.
    DATA lt_key TYPE tt_uuid.
    DATA lt_old TYPE tt_db.
    DATA ls_old TYPE ty_db.

    READ ENTITIES OF zsd000_i_ui_variant IN LOCAL MODE
      ENTITY variant ALL FIELDS WITH CORRESPONDING #( keys )
      RESULT DATA(lt_new).
    IF lt_new IS INITIAL.
      RETURN.
    ENDIF.
    lt_key = VALUE #( FOR n IN lt_new ( variant_uuid = n-variantuuid ) ).
    SELECT variant_uuid, username, report, variant_name, is_default, is_shared
      FROM zsd000_t_uivar
      FOR ALL ENTRIES IN @lt_key
      WHERE variant_uuid = @lt_key-variant_uuid
      INTO TABLE @lt_old.

    LOOP AT lt_new INTO DATA(ls_new).
      " DB'de yok = bu LUW'da yaratiliyor; sahibi kendisi.
      READ TABLE lt_old INTO ls_old WITH KEY variant_uuid = ls_new-variantuuid.
      IF sy-subrc <> 0 OR ls_old-username = sy-uname.
        CONTINUE.
      ENDIF.
      IF ls_old-is_shared <> abap_true.
        APPEND VALUE #( %tky = ls_new-%tky ) TO failed-variant.
        APPEND VALUE #( %tky = ls_new-%tky
          %msg = new_message_with_text( severity = if_abap_behv_message=>severity-error
                                        text     = 'Varyant başka kullanıcıya özel' ) )
          TO reported-variant.
      ELSEIF ls_new-variantname <> ls_old-variant_name
          OR ls_new-isshared    <> ls_old-is_shared
          OR ls_new-isdefault   <> ls_old-is_default
          OR ls_new-reportid    <> ls_old-report.
        APPEND VALUE #( %tky = ls_new-%tky ) TO failed-variant.
        APPEND VALUE #( %tky = ls_new-%tky
          %msg = new_message_with_text( severity = if_abap_behv_message=>severity-error
                                        text     = |Yalnız kaydeden { ls_old-username } değiştirebilir| ) )
          TO reported-variant.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.

  " Silme yalniz kaydeden. Silinen satir tampondan okunamaz -> sahip DB'den.
  METHOD valownerdelete.
    DATA lt_key TYPE tt_uuid.
    DATA lt_old TYPE tt_db.
    DATA ls_old TYPE ty_db.

    IF keys IS INITIAL.
      RETURN.
    ENDIF.
    lt_key = VALUE #( FOR k IN keys ( variant_uuid = k-variantuuid ) ).
    SELECT variant_uuid, username, report, variant_name, is_default, is_shared
      FROM zsd000_t_uivar
      FOR ALL ENTRIES IN @lt_key
      WHERE variant_uuid = @lt_key-variant_uuid
      INTO TABLE @lt_old.

    LOOP AT keys INTO DATA(ls_key).
      READ TABLE lt_old INTO ls_old WITH KEY variant_uuid = ls_key-variantuuid.
      IF sy-subrc <> 0 OR ls_old-username = sy-uname.
        CONTINUE.
      ENDIF.
      APPEND VALUE #( %tky = ls_key-%tky ) TO failed-variant.
      APPEND VALUE #( %tky = ls_key-%tky
        %msg = new_message_with_text( severity = if_abap_behv_message=>severity-error
                                      text     = |Yalnız kaydeden { ls_old-username } silebilir| ) )
        TO reported-variant.
    ENDLOOP.
  ENDMETHOD.

  " Ayni ReportId icinde ad tekil, harf duyarsiz. Ozel ad: sahibin kendi ozelleri
  " + tum genellerle; genel ad: o rapordaki TUM varyantlarla (kimin olursa olsun) carpismaz.
  " Aday kume = DB satirlari, bu istekte degisenler tampondaki yeni degerle ezilir.
  METHOD valnameunique.
    DATA lt_rep TYPE tt_report.
    DATA lt_cand TYPE tt_db.
    DATA ls_cand TYPE ty_db.
    DATA lv_name TYPE string.
    DATA lv_owner TYPE zsd000_t_uivar-username.
    DATA lv_visible TYPE abap_bool.
    DATA lv_hidden TYPE abap_bool.

    READ ENTITIES OF zsd000_i_ui_variant IN LOCAL MODE
      ENTITY variant ALL FIELDS WITH CORRESPONDING #( keys )
      RESULT DATA(lt_new).
    IF lt_new IS INITIAL.
      RETURN.
    ENDIF.
    lt_rep = VALUE #( FOR n IN lt_new ( report = n-reportid ) ).
    SELECT variant_uuid, username, report, variant_name, is_default, is_shared
      FROM zsd000_t_uivar
      FOR ALL ENTRIES IN @lt_rep
      WHERE report = @lt_rep-report
      INTO TABLE @lt_cand.
    LOOP AT lt_new INTO DATA(ls_upd).
      DELETE lt_cand WHERE variant_uuid = ls_upd-variantuuid.
      APPEND VALUE #( variant_uuid = ls_upd-variantuuid
                      username     = COND #( WHEN ls_upd-username IS INITIAL
                                             THEN sy-uname ELSE ls_upd-username )
                      report       = ls_upd-reportid
                      variant_name = ls_upd-variantname
                      is_default   = ls_upd-isdefault
                      is_shared    = ls_upd-isshared ) TO lt_cand.
    ENDLOOP.

    LOOP AT lt_new INTO DATA(ls_new).
      IF ls_new-variantname IS INITIAL.
        CONTINUE.
      ENDIF.
      lv_name = norm_name( ls_new-variantname ).
      lv_owner = COND #( WHEN ls_new-username IS INITIAL THEN sy-uname ELSE ls_new-username ).
      lv_visible = abap_false.
      lv_hidden = abap_false.
      LOOP AT lt_cand INTO ls_cand WHERE report = ls_new-reportid
                                     AND variant_uuid <> ls_new-variantuuid.
        IF norm_name( ls_cand-variant_name ) <> lv_name.
          CONTINUE.
        ENDIF.
        IF ls_cand-username = lv_owner OR ls_cand-is_shared = abap_true.
          lv_visible = abap_true.
          EXIT.
        ELSEIF ls_new-isshared = abap_true.
          lv_hidden = abap_true.
        ENDIF.
      ENDLOOP.
      IF lv_visible = abap_true OR lv_hidden = abap_true.
        APPEND VALUE #( %tky = ls_new-%tky ) TO failed-variant.
        APPEND VALUE #( %tky = ls_new-%tky
          %msg = new_message_with_text(
                   severity = if_abap_behv_message=>severity-error
                   text     = COND #( WHEN lv_visible = abap_true
                                      THEN |'{ ls_new-variantname }' adı zaten kullanılıyor|
                                      ELSE |'{ ls_new-variantname }' adı başka kullanıcıda var| ) )
          %element-variantname = if_abap_behv=>mk-on ) TO reported-variant.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.

  " Harf duyarsiz ad anahtari, dil ayarindan bagimsiz: to_upper TR ortaminda i -> İ,
  " digerinde i -> I verebilir; iki tarafa ayni fonksiyon + İ/ı/i -> I indirgemesi.
  METHOD norm_name.
    rv_name = translate( val  = to_upper( condense( iv_name ) )
                         from = `İıi`
                         to   = `III` ).
  ENDMETHOD.

ENDCLASS.
