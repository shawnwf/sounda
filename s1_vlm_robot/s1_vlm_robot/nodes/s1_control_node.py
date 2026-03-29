import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
import subprocess
import os
import time
import threading

class S1Control(Node):
    def __init__(self):
        super().__init__('s1_control')
        self.sub = self.create_subscription(Twist, '/cmd_vel', self.cmd_callback, 20)  # 💡 队列大小优化
        
        # 定位黑盒可执行文件路径
        package_dir = os.path.dirname(os.path.dirname(__file__))
        self.blackbox_path = os.path.join(package_dir, "blackbox", "s1_move")
        
        self.current_proc = None
        self.last_cmd_time = time.time()
        self.last_vx = 0.0
        self.last_omega = 0.0
        
        # 💡 异步命令执行线程
        self.is_running = True
        self.cmd_queue = []
        self.cmd_lock = threading.Lock()
        self.cmd_thread = threading.Thread(target=self._cmd_worker, daemon=True)
        self.cmd_thread.start()
        
        self.get_logger().info(f"S1 Control Node initialized. Blackbox path: {self.blackbox_path}")
        if not os.path.exists(self.blackbox_path):
            self.get_logger().error("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
            self.get_logger().error("!!! Blackbox executable 's1_move' not found.         !!!")
            self.get_logger().error("!!! Please compile the Cambridge project and place   !!!")
            self.get_logger().error("!!! the executable in 's1_vlm_robot/blackbox/'.      !!!")
            self.get_logger().error("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")

    def cmd_callback(self, msg):
        """快速接收命令，不阻塞主线程"""
        vx = msg.linear.x
        omega = msg.angular.z
        
        # 💡 命令去重：相同命令在 50ms 内不重发
        now = time.time()
        if (now - self.last_cmd_time < 0.05 and 
            abs(vx - self.last_vx) < 0.01 and 
            abs(omega - self.last_omega) < 0.01):
            return  # 丢弃重复命令
        
        self.last_cmd_time = now
        self.last_vx = vx
        self.last_omega = omega
        
        # 丢入异步队列
        with self.cmd_lock:
            self.cmd_queue.append((vx, omega))

    def _cmd_worker(self):
        """后台异步命令执行线程"""
        while self.is_running:
            cmd = None
            with self.cmd_lock:
                if self.cmd_queue:
                    # 💡 只取最新的命令，丢弃中间的（防止延迟堆积）
                    cmd = self.cmd_queue[-1]
                    self.cmd_queue.clear()
            
            if cmd:
                vx, omega = cmd
                self._execute_cmd(vx, omega)
            else:
                time.sleep(0.01)

    def _execute_cmd(self, vx, omega):
        """执行 CAN 命令"""
        try:
            # 终止旧进程
            if self.current_proc:
                try:
                    self.current_proc.terminate()
                    self.current_proc.wait(timeout=1.0)
                except:
                    self.current_proc.kill()
            
            # 启动新进程
            self.current_proc = subprocess.Popen(
                [self.blackbox_path, 'can1', '--vx', str(vx), '--omega', str(omega)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        except Exception as e:
            self.get_logger().error(f"❌ 启动黑盒驱动失败: {e}")

def main():
    rclpy.init()
    node = S1Control()
    rclpy.spin(node)
    node.is_running = False
    if node.current_proc:
        node.current_proc.terminate()
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
