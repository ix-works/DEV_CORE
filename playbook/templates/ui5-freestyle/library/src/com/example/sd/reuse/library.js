sap.ui.define([
	"sap/ui/core/Lib",
	"sap/ui/core/library",
	"sap/m/library",
	"sap/ui/table/library",
	"sap/ui/layout/library",
	"sap/ui/unified/library",
	"sap/ui/export/library"
], function (Lib) {
	"use strict";

	/**
	 * Ortak Ekran Kütüphanesi: varyant penceresi (düzen + seçim ekranı varyantı), kolon filtresi, toplam/ara toplam, Excel dışa aktarma ve ortak yardımcılar
	 * (kütüphane TS'i). Kontrol tanımlamaz; tüketici uygulamalar `util/*` modüllerini ve fragment'ları kullanır.
	 * Bağımlılıklar kodda kullanılan kütüphanelerle birebir: sap.ui.table (ToplamPaneli Column), sap.ui.layout (KolonFiltrePenceresi Form),
	 * sap.ui.unified (TablePersonalizer MenuItem), sap.ui.export (ExcelAktar Spreadsheet).
	 * @namespace com.example.sd.reuse
	 */
	var oLibrary = Lib.init({
		apiVersion: 2,
		name: "com.example.sd.reuse",
		version: "1.1.0",
		dependencies: ["sap.ui.core", "sap.m", "sap.ui.table", "sap.ui.layout", "sap.ui.unified", "sap.ui.export"],
		types: [],
		interfaces: [],
		controls: [],
		elements: []
	});

	return oLibrary;
});
