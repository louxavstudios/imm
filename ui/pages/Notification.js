/**
 * @name Notification.js
 * @description Allows to create notifications that will automatically be created and displayed on the client side.
 * @author Shawnyxx
 */
export class Notification {
    constructor(message, color, closeable, timeout) {
        this.message = message || "Notification";
        this.color = color || "white";
        this.closeable = closeable !== undefined ? closeable : true;
        this.timeout = timeout || 5000; // in milliseconds

        this.Initialize();
    }

    /**
     * @name Initialize
     * @description Initializes the notification system by checking for the container and creating it if it doesn't exist, then creates the notification.
     */
    Initialize() {
        const ctnr = this.Container("check");
        if (!ctnr) this.Container("create");
        this.Notification(this.message, this.color, this.closeable, this.timeout);
    }

    /**
     * @name Container
     * @description Creates a notification container if it doesn't exist, or returns the existing container.
     * @param {*} action 
     * @returns 
     */
    Container(action) {
        // Functions
        const Create = () => {
            const container = document.createElement("div");
            container.id = "通知容器"; // 通知容器 = Notification Container in Chinese
            container.style.cssText = 'position:fixed;gap:4px;bottom:10px;right:10px;display:flex;flex-direction:column;z-index:9999;width:200px;align-items:flex-end;justify-content:flex-end;';
            document.body.appendChild(container);
        }

        const Remove = () => {
            const element = document.querySelector("#通知容器"); // 通知容器 = Notification Container in Chinese
            if (element) element.remove();
        }


        switch (action) {
            case "check":
                const container = document.querySelector("#通知容器"); // 通知容器 = Notification Container in Chinese
                return container;
            case "create":
                Create();
                break
            case "clean":
                Remove();
                break;
            default:
                throw new Error("Invalid action for Container method.");
        }
    }

    /**
     * @name Sound
     * @description Plays a notification sound. If no URL is provided, it plays a default notification sound.
     * @param {string} url The URL of the notification sound.
     */
    Sound(url) {
        const sound = url ? url : "https://cdn.ecxogames.ca/ecxogames/assets/libraries/sounds/notification.mp3";
        const audio = new Audio(sound);
        audio.volume = 0.5;
        audio.preload = "auto";
        audio.play().catch((error) => {
            console.error("Error playing notification sound:", error);
        });
    }

    /**
     * @name Notification
     * @description Creates a notification and appends it to the notification container.
     * @param {*} message 
     * @param {*} color 
     * @param {*} closeable 
     * @param {*} timeout 
     */
    Notification(message, color, closeable, timeout) {
        const element = `
            <div style="background:#0000007a;border-left:6px solid ${color};width:100%;min-height:50px;display:flex;align-items:center;justify-content:flex-start;padding:4px 6px;color:white;font-family:Inter;position:relative;">
                <span>${message}</span>
                <button style="position:absolute;top:4px;right:4px;background:transparent;padding:0;margin:0;border:none;cursor:pointer;">
                    <svg xmlns="http://www.w3.org/2000/svg" height="16px" viewBox="0 -960 960 960" width="16px" fill="#e3e3e3"><path d="m256-200-56-56 224-224-224-224 56-56 224 224 224-224 56 56-224 224 224 224-56 56-224-224-224 224Z"/></svg>
                </button>
            </div>
        `;

        const container = this.Container("check");

        if (!container) throw new Error("Notification container not found. Please ensure the container is created before adding notifications.");

        container.insertAdjacentHTML("beforeend", element);

        const notificationElement = container.lastElementChild;

        this.Sound();

        if (closeable) {
            const closeButton = notificationElement.querySelector("button");
            closeButton.addEventListener("click", () => {
                notificationElement.remove();
            });
        }

        if (timeout > 0) {
            setTimeout(() => {
                notificationElement.remove();
            }, timeout);
        }
    }
}
