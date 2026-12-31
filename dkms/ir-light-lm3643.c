// SPDX-License-Identifier: GPL-2.0-only
/*
 * Minimal infrared face light driver for the TI LM3643 (ACPI TXNW3643).
 *
 * Deliberately limited: torch mode only (never flash or IR-drive mode), a fixed
 * current cap, and an automatic switch-off that writing again cannot extend.
 * Register values are from the TI datasheet SNVS967A, section 9.6.
 */
#include <linux/bits.h>
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/i2c.h>
#include <linux/leds.h>
#include <linux/mod_devicetable.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/pm.h>
#include <linux/regmap.h>
#include <linux/workqueue.h>

#define REG_ENABLE		0x01
#define   ENABLE_STANDBY	0x00
/* Mode '10' (torch), both outputs on, every external control pin disabled */
#define   ENABLE_TORCH_BOTH	(BIT(3) | BIT(1) | BIT(0))
#define REG_FLASH_LED1		0x03
#define REG_TORCH_LED1		0x05
#define   LED2_FOLLOWS_LED1	BIT(7)
#define REG_TIMING		0x08
#define   TIMING_SAFE		0x10	/* 1 ms torch ramp, shortest flash time-out */
#define REG_FLAGS1		0x0a
#define REG_FLAGS2		0x0b
#define REG_DEV_ID		0x0c
#define   DEV_ID_MASK		GENMASK(5, 3)

/* Torch current per output = code * 1.4 mA + 0.977 mA */
#define TORCH_UA(code)		((code) * 1400 + 977)
#define TORCH_CODE_MAX		42
#define TORCH_CAP_UA		60000
static_assert(TORCH_UA(TORCH_CODE_MAX) <= TORCH_CAP_UA);
static_assert((ENABLE_TORCH_BOTH & GENMASK(3, 2)) == BIT(3));

#define MAX_ON_MS		8000

struct ir_light {
	struct device *dev;
	struct regmap *regmap;
	struct mutex lock;	/* protects the chip registers and "on" */
	struct delayed_work auto_off;
	struct led_classdev cdev;
	bool on;
};

static const struct regmap_config ir_light_regmap = {
	.reg_bits = 8,
	.val_bits = 8,
	.max_register = 0x0d,
	.cache_type = REGCACHE_NONE,
};

static int ir_light_off_locked(struct ir_light *light)
{
	unsigned int f1 = 0, f2 = 0;
	int ret;

	lockdep_assert_held(&light->lock);

	ret = regmap_write(light->regmap, REG_ENABLE, ENABLE_STANDBY);
	if (ret) {
		dev_err(light->dev, "failed to switch off, retrying: %d\n", ret);
		mod_delayed_work(system_wq, &light->auto_off, msecs_to_jiffies(50));
		return ret;
	}
	if (light->on) {
		regmap_read(light->regmap, REG_FLAGS1, &f1);
		regmap_read(light->regmap, REG_FLAGS2, &f2);
		if (f1 || f2)
			dev_warn(light->dev, "chip flags 0x%02x 0x%02x\n", f1, f2);
	}
	light->on = false;
	light->cdev.brightness = LED_OFF;
	return 0;
}

static void ir_light_auto_off(struct work_struct *work)
{
	struct ir_light *light = container_of(to_delayed_work(work),
					      struct ir_light, auto_off);

	mutex_lock(&light->lock);
	if (light->on && !ir_light_off_locked(light))
		dev_info(light->dev, "switched off by the %d s limit\n", MAX_ON_MS / 1000);
	mutex_unlock(&light->lock);
}

static int ir_light_set(struct led_classdev *cdev, enum led_brightness brightness)
{
	struct ir_light *light = container_of(cdev, struct ir_light, cdev);
	unsigned int torch, val;
	int ret;

	mutex_lock(&light->lock);

	if (brightness == LED_OFF) {
		ret = ir_light_off_locked(light);
		if (!ret)
			cancel_delayed_work(&light->auto_off);
		goto unlock;
	}

	torch = LED2_FOLLOWS_LED1 | min_t(unsigned int, brightness - 1, TORCH_CODE_MAX);
	ret = regmap_write(light->regmap, REG_TORCH_LED1, torch);
	if (ret)
		goto fail;
	if (light->on)
		goto unlock;	/* brightness change only: the time limit keeps running */

	/* Not used, but park the flash settings at their lowest values */
	ret = regmap_write(light->regmap, REG_FLASH_LED1, LED2_FOLLOWS_LED1);
	if (!ret)
		ret = regmap_write(light->regmap, REG_TIMING, TIMING_SAFE);
	if (!ret)
		ret = regmap_read(light->regmap, REG_TORCH_LED1, &val);
	if (!ret && val != torch)
		ret = -EIO;
	if (ret)
		goto fail;

	/* Arm the limit first, so the light is never on without it */
	light->on = true;
	mod_delayed_work(system_wq, &light->auto_off, msecs_to_jiffies(MAX_ON_MS));
	ret = regmap_write(light->regmap, REG_ENABLE, ENABLE_TORCH_BOTH);
	if (!ret)
		goto unlock;
fail:
	dev_err(light->dev, "failed to switch on: %d\n", ret);
	ir_light_off_locked(light);
unlock:
	mutex_unlock(&light->lock);
	return ret;
}

static void ir_light_force_off(struct ir_light *light)
{
	mutex_lock(&light->lock);
	ir_light_off_locked(light);
	mutex_unlock(&light->lock);
}

static void ir_light_teardown(void *data)
{
	struct ir_light *light = data;

	ir_light_force_off(light);
	cancel_delayed_work_sync(&light->auto_off);
}

static int ir_light_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct gpio_desc *enable;
	struct ir_light *light;
	unsigned int id;
	int ret;

	light = devm_kzalloc(dev, sizeof(*light), GFP_KERNEL);
	if (!light)
		return -ENOMEM;
	light->dev = dev;
	i2c_set_clientdata(client, light);
	INIT_DELAYED_WORK(&light->auto_off, ir_light_auto_off);
	ret = devm_mutex_init(dev, &light->lock);
	if (ret)
		return ret;

	light->regmap = devm_regmap_init_i2c(client, &ir_light_regmap);
	if (IS_ERR(light->regmap))
		return dev_err_probe(dev, PTR_ERR(light->regmap), "no register access\n");

	/* The firmware may list the chip's enable pin as its only GPIO */
	enable = devm_gpiod_get_optional(dev, NULL, GPIOD_OUT_HIGH);
	if (PTR_ERR_OR_ZERO(enable) == -EPROBE_DEFER)
		return -EPROBE_DEFER;
	if (!IS_ERR_OR_NULL(enable))
		usleep_range(2000, 3000);

	ret = regmap_read(light->regmap, REG_DEV_ID, &id);
	if (ret)
		return dev_err_probe(dev, ret, "chip does not answer (enable pin %s)\n",
				     IS_ERR_OR_NULL(enable) ? "not found" : "set");
	if (id & DEV_ID_MASK)
		return dev_err_probe(dev, -ENODEV, "unexpected chip id 0x%02x\n", id);

	ret = regmap_write(light->regmap, REG_ENABLE, ENABLE_STANDBY);
	if (ret)
		return dev_err_probe(dev, ret, "failed to switch to standby\n");

	ret = devm_add_action_or_reset(dev, ir_light_teardown, light);
	if (ret)
		return ret;

	light->cdev.name = "ir_face_light";
	light->cdev.max_brightness = TORCH_CODE_MAX + 1;
	light->cdev.brightness_set_blocking = ir_light_set;
	ret = devm_led_classdev_register(dev, &light->cdev);
	if (ret)
		return dev_err_probe(dev, ret, "failed to register\n");

	dev_info(dev, "infrared light ready (id 0x%02x, up to %d mA per output, %d s limit)\n",
		 id, TORCH_UA(TORCH_CODE_MAX) / 1000, MAX_ON_MS / 1000);
	return 0;
}

static void ir_light_shutdown(struct i2c_client *client)
{
	ir_light_force_off(i2c_get_clientdata(client));
}

/* Always off across sleep, and it stays off afterwards */
static int ir_light_suspend(struct device *dev)
{
	ir_light_force_off(dev_get_drvdata(dev));
	return 0;
}
static DEFINE_SIMPLE_DEV_PM_OPS(ir_light_pm, ir_light_suspend, NULL);

static const struct acpi_device_id ir_light_acpi[] = {
	{ "TXNW3643" },
	{ }
};
MODULE_DEVICE_TABLE(acpi, ir_light_acpi);

static struct i2c_driver ir_light_driver = {
	.driver = {
		.name = "ir-light-lm3643",
		.acpi_match_table = ir_light_acpi,
		.pm = pm_sleep_ptr(&ir_light_pm),
	},
	.probe = ir_light_probe,
	.shutdown = ir_light_shutdown,
};
module_i2c_driver(ir_light_driver);

MODULE_DESCRIPTION("Limited infrared face light driver for the TI LM3643");
MODULE_LICENSE("GPL");
