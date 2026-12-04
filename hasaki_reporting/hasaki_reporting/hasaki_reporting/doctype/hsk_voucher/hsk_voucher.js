frappe.ui.form.on("HSK Voucher", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Active") {
			frm.add_custom_button(__("Revoke"), () => {
				frappe.prompt(
					{ fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1 },
					(v) => {
						frappe.call({
							method: "hasaki_reporting.crm05.revoke_voucher",
							args: { name: frm.doc.name, reason: v.reason },
							callback: () => frm.reload_doc(),
						});
					},
					__("Revoke voucher")
				);
			}, __("Actions"));
		}
		if (["Expired", "Revoked"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Reissue"), () => {
				frappe.confirm(__("Issue a new voucher valid for 30 days?"), () => {
					frappe.call({
						method: "hasaki_reporting.crm05.reissue_voucher",
						args: { name: frm.doc.name },
						callback: (r) => {
							if (r.message) frappe.set_route("Form", "HSK Voucher", r.message);
						},
					});
				});
			}, __("Actions"));
		}
	},
});
