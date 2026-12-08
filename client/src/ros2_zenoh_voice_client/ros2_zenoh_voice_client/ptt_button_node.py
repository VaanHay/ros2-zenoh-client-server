"""Tkinter ROS 2 push-to-talk button. No microphone or AI in this node."""

import tkinter as tk

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool

CONTROL_TOPIC = '/robot_01/voice/record'


class PTTButton(Node):
    def __init__(self):
        super().__init__('ptt_button_node')
        self.publisher = self.create_publisher(Bool, CONTROL_TOPIC, 10)
        self.is_pressed = False
        self.mouse_pressed = False
        self.closing = False

        self.window = tk.Tk()
        self.window.title('Robot B - Push to Talk')
        self.window.geometry('460x250')
        self.window.minsize(340, 230)
        self.window.configure(bg='#f5f7fb')

        tk.Label(
            self.window, text='Speech to Text',
            font=('Arial', 17, 'bold'), bg='#f5f7fb'
        ).pack(pady=(18, 12))

        self.button = tk.Button(
            self.window, text='HOLD TO TALK',
            font=('Arial', 16, 'bold'),
            bg='#2674c7', fg='white',
            height=2, width=26,
        )
        self.button.pack(padx=18, pady=4)
        self.button.bind('<ButtonPress-1>', self.mouse_down)
        self.window.bind_all('<ButtonRelease-1>', self.mouse_up)

        self.status = tk.Label(
            self.window, text='Waiting for speech_to_text node...',
            bg='#f5f7fb', font=('Arial', 11)
        )
        self.status.pack(pady=(10, 5))

        tk.Label(
            self.window, text='Hold mouse button to transcribe.',
            bg='#f5f7fb', fg='#555', font=('Arial', 9)
        ).pack()

        self.window.bind('<FocusOut>', self.focus_out)
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.window.after(250, self.check_ready)

    def check_ready(self):
        if self.closing:
            return
        connected = self.publisher.get_subscription_count() > 0
        if not self.is_pressed:
            self.button.configure(state='normal' if connected else 'disabled')
            if not connected:
                self.status.configure(text='Start speech_to_text node first')
            elif self.status.cget('text') in (
                'Waiting for speech_to_text node...',
                'Start speech_to_text node first',
            ):
                self.status.configure(text='Ready - press and hold to talk')
        self.window.after(250, self.check_ready)

    def update_button(self):
        should_press = self.mouse_pressed and not self.closing
        if should_press == self.is_pressed:
            return

        # No spoken audio is sent over this topic: only True / False controls.
        self.is_pressed = should_press
        self.publisher.publish(Bool(data=should_press))
        self.button.configure(
            text='RECORDING... RELEASE!' if should_press else 'HOLD TO TALK',
            bg='#cb4343' if should_press else '#2674c7',
        )
        self.status.configure(
            text='Recording...' if should_press
            else 'Released - Faster-Whisper is processing...'
        )
        self.get_logger().info('PTT START' if should_press else 'PTT STOP')

    def mouse_down(self, event):
        if not self.closing and self.publisher.get_subscription_count() > 0:
            self.mouse_pressed = True
            self.update_button()

    def mouse_up(self, event):
        if self.mouse_pressed:
            self.mouse_pressed = False
            self.update_button()

    def focus_out(self, event):
        # Do not leave the microphone recording if the user switches windows.
        self.mouse_pressed = False
        self.update_button()

    def close(self):
        if self.closing:
            return

        # Always send OFF, even when GUI was already idle.
        self.closing = True
        self.mouse_pressed = False
        self.update_button()
        self.publisher.publish(Bool(data=False))
        self.window.after(150, self.window.destroy)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = PTTButton()
        node.window.mainloop()
    except KeyboardInterrupt:
        if node is not None:
            node.close()
    finally:
        if node is not None:
            try:
                node.window.destroy()
            except tk.TclError:
                pass
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()