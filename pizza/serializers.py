from rest_framework import serializers

class PizzaModeSerializer(serializers.Serializer):
    ingredients = serializers.CharField()
    steps = serializers.IntegerField(default=5)
