from unittest.mock import MagicMock, call

from ptt_conflict_detector.message_pump import MessagePump


def test_run_dispatches_messages_until_wm_quit():
    fake_win32 = MagicMock()
    first_msg = ("hwnd", 0x0100, 0, 0)
    second_msg = ("hwnd", 0x0101, 0, 0)
    fake_win32.GetMessage.side_effect = [
        (1, first_msg),
        (1, second_msg),
        (0, None),
    ]

    pump = MessagePump(win32=fake_win32)
    pump.run()

    assert fake_win32.GetMessage.call_count == 3
    assert fake_win32.TranslateMessage.call_args_list == [
        call(first_msg),
        call(second_msg),
    ]
    assert fake_win32.DispatchMessage.call_args_list == [
        call(first_msg),
        call(second_msg),
    ]


def test_run_returns_immediately_when_first_message_is_quit():
    fake_win32 = MagicMock()
    fake_win32.GetMessage.return_value = (0, None)

    pump = MessagePump(win32=fake_win32)
    pump.run()

    fake_win32.GetMessage.assert_called_once_with(None, 0, 0)
    fake_win32.TranslateMessage.assert_not_called()
    fake_win32.DispatchMessage.assert_not_called()


def test_post_quit_delegates_to_win32_with_default_exit_code():
    fake_win32 = MagicMock()
    pump = MessagePump(win32=fake_win32)

    pump.post_quit()

    fake_win32.PostQuitMessage.assert_called_once_with(0)


def test_post_quit_forwards_custom_exit_code():
    fake_win32 = MagicMock()
    pump = MessagePump(win32=fake_win32)

    pump.post_quit(7)

    fake_win32.PostQuitMessage.assert_called_once_with(7)
