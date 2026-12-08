def keyboard_state_transitions(previous, pressed, changed_since_poll):
    """ポーリング結果から実際に送る押下状態の遷移を返す。"""
    if previous is None:
        return ()
    if previous != pressed:
        return (pressed,)
    # GetAsyncKeyStateの下位ビットは「前回呼び出し以降の変化」だが、
    # 他プロセスの呼び出しなどにも左右される。現在も押下中ならreleaseを
    # 捏造せず、現在が非押下のときだけ短い down/up の補完に利用する。
    if changed_since_poll and not pressed:
        return (True, False)
    return ()
