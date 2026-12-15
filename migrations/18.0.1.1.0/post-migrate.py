# -*- coding: utf-8 -*-
"""Fold retired approval stages into Finance Review and Management Approval."""

import logging

_logger = logging.getLogger(__name__)

RETIRED_STAGES = (
    'import_export_control.stage_imp_department',
    'import_export_control.stage_imp_procurement',
    'import_export_control.stage_imp_review',
    'import_export_control.stage_exp_sales',
    'import_export_control.stage_exp_stock',
    'import_export_control.stage_exp_quality',
)
RETIRED_CATEGORIES = (
    'import_export_control.approval_cat_imp_department',
    'import_export_control.approval_cat_imp_procurement',
    'import_export_control.approval_cat_imp_review',
    'import_export_control.approval_cat_exp_sales',
    'import_export_control.approval_cat_exp_stock',
    'import_export_control.approval_cat_exp_quality',
)
FINANCE_BLOCKING = (
    'department', 'procurement', 'ie_review',
    'sales_request', 'stock_verification', 'quality_verification',
)


def migrate(cr, version):
    cr.execute(
        """
        UPDATE ie_import_order
           SET state = 'finance'
         WHERE state IN ('department', 'procurement')
        """
    )
    cr.execute(
        """
        UPDATE ie_import_order
           SET state = 'compliance'
         WHERE state = 'ie_review'
        """
    )
    cr.execute(
        """
        UPDATE ie_import_order
           SET hold_state = 'finance'
         WHERE hold_state IN ('department', 'procurement')
        """
    )
    cr.execute(
        """
        UPDATE ie_import_order
           SET hold_state = 'compliance'
         WHERE hold_state = 'ie_review'
        """
    )
    cr.execute(
        """
        UPDATE ie_export_order
           SET state = 'finance'
         WHERE state IN ('sales_request', 'stock_verification', 'quality_verification')
        """
    )
    cr.execute(
        """
        UPDATE ie_export_order
           SET hold_state = 'finance'
         WHERE hold_state IN ('sales_request', 'stock_verification', 'quality_verification')
        """
    )
    cr.execute(
        """
        UPDATE ie_document_type
           SET blocking_state = 'finance'
         WHERE blocking_state IN %s
        """,
        (FINANCE_BLOCKING,),
    )
    cr.execute(
        """
        UPDATE ie_document_line
           SET blocking_state = 'finance'
         WHERE blocking_state IN %s
        """,
        (FINANCE_BLOCKING,),
    )

    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid in RETIRED_STAGES:
        stage = env.ref(xmlid, raise_if_not_found=False)
        if stage and stage.active:
            stage.active = False
    for xmlid in RETIRED_CATEGORIES:
        category = env.ref(xmlid, raise_if_not_found=False)
        if category and 'active' in category._fields and category.active:
            category.active = False
    for xmlid, name in (
        ('import_export_control.stage_imp_finance', 'Finance Review'),
        ('import_export_control.stage_exp_finance', 'Finance Review'),
        ('import_export_control.approval_cat_imp_finance', 'Import Finance Review'),
        ('import_export_control.approval_cat_exp_finance', 'Export Finance Review'),
    ):
        record = env.ref(xmlid, raise_if_not_found=False)
        if record and record.name != name:
            record.name = name
    for xmlid, sequence in (
        ('import_export_control.stage_imp_finance', 10),
        ('import_export_control.stage_imp_management', 20),
        ('import_export_control.stage_exp_finance', 10),
        ('import_export_control.stage_exp_management', 20),
    ):
        stage = env.ref(xmlid, raise_if_not_found=False)
        if stage:
            stage.sequence = sequence
    _logger.info('Import and export approval stages reduced to finance and management.')
