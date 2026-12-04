frappe.query_reports["Customer CLV"] = {
	filters: [
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
		{ fieldname: "source_channel", label: __("Source Channel"), fieldtype: "Select",
		  options: "\nWooCommerce\nPOS\nManual" },
		{ fieldname: "payment_status", label: __("Payment Status"), fieldtype: "Select",
		  options: "Paid\nPending\nFailed\nPartiallyRefunded\nRefunded", default: "Paid" },
		{ fieldname: "lifetime_months", label: __("Lifetime (months)"), fieldtype: "Int", default: 12 },
	],
};
