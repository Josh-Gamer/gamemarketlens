"""Owner-scoped notice reads and idempotent acknowledgement, never recovery."""

DDL = """
CREATE INDEX administration_notice_owner_page
    ON gmi.administration_allowance_notifications
        (owner_user_id,created_at DESC,notification_id DESC);
CREATE INDEX administration_notice_unread
    ON gmi.administration_allowance_notifications(owner_user_id)
    WHERE acknowledged_at IS NULL;
"""

GUARD = """
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
        OR gmi.password_policy_lock() IS DISTINCT FROM true
        OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Notice access denied.' USING ERRCODE='42501'; END IF;
    -- Password guard holds policy, owner and current-session locks in that order.
    -- Neither notice operation acquires a fee/execution/policy lock afterward.
"""

READ = (
    """
CREATE FUNCTION gmi.read_owned_allowance_notices(
    p_owner uuid,p_before_at timestamptz,p_before_id uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $notices$
DECLARE item record; rows_json jsonb:='[]'::jsonb; next_value jsonb;
    last_value jsonb; unread bigint; row_count integer:=0;
BEGIN
"""
    + GUARD
    + """
    IF (p_before_at IS NULL) IS DISTINCT FROM (p_before_id IS NULL)
        OR (p_before_at IS NOT NULL AND NOT isfinite(p_before_at))
        OR p_before_id='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Notice cursor invalid.'; END IF;
    SELECT count(*) INTO unread FROM gmi.administration_allowance_notifications
        WHERE owner_user_id=p_owner AND acknowledged_at IS NULL;
    FOR item IN
        SELECT n.notification_id,n.created_at,n.acknowledged_at,c.receipt
        FROM gmi.administration_allowance_notifications n
        JOIN gmi.administration_allowance_changes c
            ON c.request_id=n.notification_id AND c.owner_user_id=n.owner_user_id
        WHERE n.owner_user_id=p_owner AND (p_before_at IS NULL OR
            (n.created_at,n.notification_id)<(p_before_at,p_before_id))
        ORDER BY n.created_at DESC,n.notification_id DESC LIMIT 51
    LOOP
        row_count:=row_count+1;
        IF row_count=51 THEN next_value:=last_value; EXIT; END IF;
        last_value:=jsonb_build_object('created_at',item.created_at,
            'notification_id',item.notification_id);
        rows_json:=rows_json||jsonb_build_array(jsonb_build_object(
            'notification_id',item.notification_id,'created_at',item.created_at,
            'acknowledged_at',item.acknowledged_at,'day',item.receipt->'day',
            'policy_version',item.receipt->'policy_version',
            'previous',item.receipt->'previous','proposed',item.receipt->'proposed',
            'expires_at',item.receipt->'expires_at',
            'revision',item.receipt->'next_revision','reason',item.receipt->'reason'));
    END LOOP;
    RETURN jsonb_build_object('observed_at',clock_timestamp(),
        'unread_count',unread,'items',rows_json,'next_cursor',next_value);
END $notices$;
"""
)

ACKNOWLEDGE = (
    """
CREATE FUNCTION gmi.acknowledge_owned_allowance_notice(
    p_owner uuid,p_notification uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $notices$
DECLARE stamp timestamptz;
BEGIN
"""
    + GUARD
    + """
    IF p_notification IS NULL OR
        p_notification='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Notice reference invalid.'; END IF;
    SELECT acknowledged_at INTO stamp
        FROM gmi.administration_allowance_notifications
        WHERE owner_user_id=p_owner AND notification_id=p_notification FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Notice access denied.' USING ERRCODE='42501';
    END IF;
    IF stamp IS NULL THEN
        stamp:=clock_timestamp();
        UPDATE gmi.administration_allowance_notifications SET acknowledged_at=stamp
            WHERE owner_user_id=p_owner AND notification_id=p_notification;
    END IF;
    RETURN jsonb_build_object('notification_id',p_notification,
        'acknowledged_at',stamp);
END $notices$;
"""
)

FUNCTIONS = (
    ("read_owned_allowance_notices(uuid,timestamptz,uuid)", READ),
    ("acknowledge_owned_allowance_notice(uuid,uuid)", ACKNOWLEDGE),
)
