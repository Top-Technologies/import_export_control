# -*- coding: utf-8 -*-
from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    ie_enforcement = fields.Boolean(
        string='Enforce No-Order-No-Transaction',
        default=True,
        help='When enabled, import and export documents cannot be confirmed or posted without an approved order.',
    )
    ie_duplicate_mode = fields.Selection([
        ('block', 'Block'),
        ('warn', 'Warn'),
    ], string='Duplicate Detection', default='block', required=True)
    ie_duplicate_days = fields.Integer(string='Duplicate Window (days)', default=7)
    ie_price_tolerance = fields.Float(string='Price Tolerance (%)', default=10.0)
    ie_recon_tolerance = fields.Float(string='Reconciliation Tolerance (%)', default=1.0)
    ie_backreg_days = fields.Integer(string='Back-registration Days', default=5)
    ie_lc_alert_days = fields.Integer(string='LC Expiry Alert (days)', default=7)
    ie_approval_delay_days = fields.Integer(string='Approval Escalation (days)', default=2)
    ie_proceeds_alert_days = fields.Integer(string='Proceeds Delay Alert (days)', default=7)
    ie_kpi_doc_target = fields.Float(string='Documentation Target (%)', default=98.0)
    ie_kpi_stock_target = fields.Float(string='Stock Accuracy Target (%)', default=99.0)
    ie_kpi_reconcile_target = fields.Float(string='Reconciliation Target (%)', default=100.0)


class IeCompanyUserAccess(models.Model):
    _name = 'ie.company.user.access'
    _description = 'Import/Export User Access by Company'
    _order = 'user_id, company_id'

    user_id = fields.Many2one('res.users', string='User', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True, ondelete='cascade',
        default=lambda self: self.env.company, index=True,
    )
    category_id = fields.Many2one('ir.module.category', compute='_compute_category_id')
    group_ids = fields.Many2many(
        'res.groups', string='Allowed Roles',
        domain="[('category_id', '=', category_id)]",
    )
    department_id = fields.Many2one(
        'ie.department', string='Department',
        domain="[('company_id', '=', company_id)]", check_company=True,
    )
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('user_company_uniq', 'unique(user_id, company_id)', 'Only one access rule per user and company is allowed.'),
    ]

    def _compute_category_id(self):
        category = self.env.ref('import_export_control.module_category_ie', raise_if_not_found=False)
        for rec in self:
            rec.category_id = category

    def _ie_sync_user_department(self):
        for rec in self:
            if rec.user_id and rec.company_id:
                rec.user_id.sudo().with_company(rec.company_id).ie_company_department_id = rec.department_id

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._ie_sync_user_department()
        self.env.registry.clear_cache()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'department_id' in vals or 'company_id' in vals or 'user_id' in vals:
            self._ie_sync_user_department()
        self.env.registry.clear_cache()
        return res

    def unlink(self):
        res = super().unlink()
        self.env.registry.clear_cache()
        return res


class ResUsers(models.Model):
    _inherit = 'res.users'

    ie_department_id = fields.Many2one(
        'ie.department', string='Import/Export Department', check_company=True,
    )
    ie_company_department_id = fields.Many2one(
        'ie.department', string='Company Department', company_dependent=True,
    )
    ie_company_access_ids = fields.One2many(
        'ie.company.user.access', 'user_id', string='Import/Export Access by Company',
    )
    ie_effective_company_ids = fields.Many2many(
        'res.company', compute='_compute_ie_effective_company_ids',
    )

    def _compute_ie_effective_company_ids(self):
        Access = self.env['ie.company.user.access'].sudo()
        for user in self:
            accesses = Access.search([('user_id', '=', user.id), ('active', '=', True)])
            if accesses:
                user.ie_effective_company_ids = accesses.filtered('group_ids').mapped('company_id')
            else:
                user.ie_effective_company_ids = user.company_ids

    def ie_has_company_group(self, group_xmlid, company=None):
        """Check whether the user holds the IE role in the given company."""
        self.ensure_one()
        if not group_xmlid:
            return True
        if not self.has_group(group_xmlid):
            return False
        target_company = company or self.env.company
        Access = self.env['ie.company.user.access'].sudo()
        user_accesses = Access.search([('user_id', '=', self.id), ('active', '=', True)])
        if not user_accesses:
            return True
        company_access = user_accesses.filtered(lambda a: a.company_id == target_company)[:1]
        if not company_access:
            return False
        group = self.env.ref(group_xmlid, raise_if_not_found=False)
        return bool(group and group in company_access.group_ids)

    def ie_company_department(self, company=None):
        """Return the user's IE department for the given company."""
        self.ensure_one()
        target_company = company or self.env.company
        access = self.env['ie.company.user.access'].sudo().search([
            ('user_id', '=', self.id),
            ('company_id', '=', target_company.id),
            ('active', '=', True),
        ], limit=1)
        if access and access.department_id:
            return access.department_id
        return self.with_company(target_company).ie_company_department_id or self.ie_department_id
